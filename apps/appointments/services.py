"""
پیشنهاد هوشمند زمان مراجعه بر اساس تراکم.

برای هر نوبت آزاد امتیاز «شلوغی» محاسبه می‌شود (کمتر = بهتر):
    occupancy  = نوبت‌های رزرو شده همان بازه ÷ ظرفیت
    history    = میانگین مراجعه در همان روزِ هفته و ساعت در ۸ هفته گذشته ÷ ظرفیت ساعتی
    distance   = نزدیکی زمان (زودتر بهتر)
    score      = 0.55·occupancy + 0.30·history + 0.15·distance
سپس متنوع‌ترین گزینه‌ها (حداکثر ۲ پیشنهاد در هر روز با فاصله حداقل یک ساعت) انتخاب می‌شوند.
"""
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from apps.core.models import Branch, SiteSettings

from .models import Appointment, Holiday, WorkingHours, iran_weekday

HISTORY_WEEKS = 8


@dataclass
class Slot:
    branch_id: int
    start: datetime
    end: datetime
    capacity: int
    booked: int
    history: float = 0.0
    score: float = 0.0

    @property
    def free(self):
        return self.capacity - self.booked

    @property
    def load_label(self):
        load = 0.6 * (self.booked / self.capacity) + 0.4 * min(self.history, 1.0)
        if load < 0.35:
            return "quiet", "خلوت"
        if load < 0.7:
            return "normal", "متوسط"
        return "busy", "شلوغ"

    @property
    def key(self):
        return f"{self.branch_id}|{self.start.isoformat()}"


def _history_profile(branch: Branch) -> dict:
    """میانگین تعداد مراجعه به ازای (روز هفته، ساعت) در هفته‌های اخیر."""
    since = timezone.now() - timedelta(weeks=HISTORY_WEEKS)
    starts = Appointment.objects.filter(branch=branch, start__gte=since, start__lt=timezone.now(),
                                        status__in=["checked_in", "done", "no_show", "booked"]) \
        .values_list("start", flat=True)
    c = Counter()
    for s in starts:
        ls = timezone.localtime(s)
        c[(iran_weekday(ls), ls.hour)] += 1
    return {k: v / HISTORY_WEEKS for k, v in c.items()}


def candidate_slots(branch: Branch, days: int | None = None, now=None) -> list[Slot]:
    s = SiteSettings.load()
    now = now or timezone.now()
    days = days if days is not None else s.max_delivery_days
    earliest = now + timedelta(minutes=s.min_prepare_minutes)
    tz = timezone.get_current_timezone()
    today = timezone.localtime(now).date()
    last_day = today + timedelta(days=days)

    holidays = set(Holiday.objects.filter(date__range=(today, last_day))
                   .filter(branch__isnull=True).values_list("date", flat=True)) | \
        set(Holiday.objects.filter(date__range=(today, last_day), branch=branch).values_list("date", flat=True))
    hours = list(WorkingHours.objects.filter(branch=branch))
    booked = Counter(
        Appointment.objects.filter(branch=branch, start__gte=now, start__lte=now + timedelta(days=days + 1),
                                   status__in=Appointment.ACTIVE).values_list("start", flat=True)
    )
    history = _history_profile(branch)

    slots = []
    for d in range(days + 1):
        day = today + timedelta(days=d)
        if day in holidays:
            continue
        for wh in (h for h in hours if h.weekday == iran_weekday(day)):
            cur = datetime.combine(day, wh.open_time, tzinfo=tz)
            close = datetime.combine(day, wh.close_time, tzinfo=tz)
            step = timedelta(minutes=wh.slot_minutes)
            slots_per_hour = max(60 / wh.slot_minutes, 1)
            while cur + step <= close:
                if cur >= earliest:
                    b = booked.get(cur, 0)
                    if b < wh.capacity_per_slot:
                        hist = history.get((iran_weekday(day), cur.hour), 0) / (wh.capacity_per_slot * slots_per_hour)
                        slots.append(Slot(branch.pk, cur, cur + step, wh.capacity_per_slot, b, hist))
                cur += step
    span = max(days, 1)
    for sl in slots:
        dist = (timezone.localtime(sl.start).date() - today).days / span
        sl.score = 0.55 * (sl.booked / sl.capacity) + 0.30 * min(sl.history, 1.0) + 0.15 * dist
    return slots


def suggest(slots: list[Slot], n: int = 6) -> list[Slot]:
    picked, per_day = [], Counter()
    for sl in sorted(slots, key=lambda x: (round(x.score, 3), x.start)):
        day = timezone.localtime(sl.start).date()
        if per_day[day] >= 2:
            continue
        if any(abs((sl.start - p.start).total_seconds()) < 3600 for p in picked):
            continue
        picked.append(sl)
        per_day[day] += 1
        if len(picked) >= n:
            break
    return sorted(picked, key=lambda x: x.start)


class BookingError(Exception):
    pass


def book(order, branch_id: int, start_iso: str) -> Appointment:
    try:
        start = datetime.fromisoformat(start_iso)
    except ValueError:
        raise BookingError("زمان انتخابی نامعتبر است.") from None
    with transaction.atomic():
        branch = Branch.objects.select_for_update().get(pk=branch_id, is_active=True)  # قفل برای جلوگیری از رزرو همزمان
        valid = {sl.start: sl for sl in candidate_slots(branch)}
        slot = valid.get(start)
        if slot is None:
            raise BookingError("این نوبت دیگر در دسترس نیست؛ لطفاً زمان دیگری انتخاب کنید.")
        appt = getattr(order, "appointment", None)
        if appt:
            appt.branch, appt.start, appt.end, appt.status = branch, slot.start, slot.end, Appointment.Status.BOOKED
            appt.save()
        else:
            appt = Appointment.objects.create(order=order, branch=branch, start=slot.start, end=slot.end)
    return appt
