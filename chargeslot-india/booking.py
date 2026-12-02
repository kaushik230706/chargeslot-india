"""ChargeSlot India - booking engine. Every booking rule lives in this file."""
import math, random, re, threading, time
from dataclasses import dataclass

RADIUS_KM, HOLD_S, MAX_STRIKES, IST = 2.0, 15 * 60, 3, 19800
SESSION_S, MAX_CODE_TRIES = 40 * 60, 5
FEE = 20  # booking fee in Rs, adjusted in the charging bill (dummy payments only)

# Sample data (name, area, lat, lng, connector, price, slots). Not real operators.
STATIONS = [
    ("ChargeSlot Madhapur", "Madhapur", 17.4510, 78.3880, "CCS2 60 kW", "Rs 17/kWh", 4),
    ("ChargeSlot Durgam Cheruvu", "Durgam Cheruvu", 17.4370, 78.3920, "CCS2 30 kW", "Rs 16/kWh", 3),
    ("ChargeSlot HITEC City", "HITEC City", 17.4435, 78.3772, "Type 2 7 kW", "Rs 14/kWh", 5),
    ("ChargeSlot Jubilee Hills", "Jubilee Hills", 17.4325, 78.4070, "CCS2 50 kW", "Rs 17/kWh", 2),
    ("ChargeSlot Kondapur", "Kondapur", 17.4600, 78.3640, "CCS2 120 kW", "Rs 21/kWh", 6),
    ("ChargeSlot Gachibowli", "Gachibowli", 17.4401, 78.3489, "CCS2 30 kW", "Rs 16/kWh", 3),
    ("ChargeSlot Banjara Hills", "Banjara Hills", 17.4156, 78.4347, "Type 2 22 kW", "Rs 15/kWh", 4),
    ("ChargeSlot Kukatpally", "Kukatpally", 17.4948, 78.3996, "CCS2 60 kW", "Rs 18/kWh", 5),
]


class BookingError(Exception):
    """Raised with a user-friendly message when a rule blocks an action."""


def dummy_gateway(method, ref, amount):
    """Fake payment gateway for the prototype. It never touches real money."""
    ref = (ref or "").strip().lower()
    if method == "upi":
        if not re.fullmatch(r"[\w.\-]{2,}@[a-z]{2,}", ref):
            raise BookingError("Enter a valid UPI ID, for example name@okaxis.")
        if ref.endswith("@fail"):
            raise BookingError("Payment declined by the bank (test). Try another UPI ID.")
    elif method == "card":
        digits = re.sub(r"\D", "", ref)
        if digits == "4000000000000002":
            raise BookingError("Card declined (test card).")
        if digits != "4242424242424242":
            raise BookingError("Dummy gateway: use the test card 4242 4242 4242 4242.")
    else:
        raise BookingError("Choose a payment method.")
    return "TXN" + str(random.randint(10**9, 10**10 - 1))


@dataclass
class Booking:
    uid: str
    sid: int
    slot_id: str
    start: float      # when the slot is actually free
    expires: float    # start + 15 min: released at this instant
    code: str
    state: str = "held"   # held -> charging
    began: float = 0.0
    tries: int = 0
    txn: str = ""
    method: str = ""


@dataclass
class Slot:
    id: str
    label: str
    busy_until: float = None   # another driver's session ends at this time
    booking: Booking = None


def haversine(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    a = math.sin((lat2 - lat1) * p / 2) ** 2 + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(a))


class Engine:
    def __init__(self, clock=None, speed=1, seed=7):
        self.clock, self.speed = clock or time.time, speed
        self.lock = threading.RLock()      # one booking at a time = no double booking
        self.bookings, self.strikes = {}, {}
        rnd, now = random.Random(seed), self.clock()
        self.stations = []
        for sid, (name, area, lat, lng, conn, price, n) in enumerate(STATIONS):
            slots = [Slot(f"{sid}-{i}", f"Slot {i + 1}", now + rnd.randint(2, 40) * 60 if rnd.random() < .55 else None) for i in range(n)]
            self.stations.append(dict(id=sid, name=name, area=area, lat=lat, lng=lng, connector=conn, price=price, slots=slots))

    # ---- helpers -------------------------------------------------------
    def status(self, sl, now):
        if sl.booking:
            return sl.booking.state
        if sl.busy_until:
            return "soon" if sl.busy_until - now <= HOLD_S else "busy"
        return "free"

    def strikes_today(self, uid):
        day = lambda t: int((t + IST) // 86400)
        now = self.clock()
        return sum(day(t) == day(now) for t in self.strikes.get(uid, []))

    def _release(self, uid, strike=False):
        b = self.bookings.pop(uid)
        sl = self._slot(b.sid, b.slot_id)
        sl.booking = None
        if b.state == "charging":
            sl.busy_until = None
        if strike:
            self.strikes.setdefault(uid, []).append(self.clock())

    def _slot(self, sid, slot_id):
        for sl in self.stations[sid]["slots"]:
            if sl.id == slot_id:
                return sl
        raise BookingError("Unknown slot.")

    def _tick(self):
        now = self.clock()
        for st in self.stations:
            for sl in st["slots"]:
                if sl.busy_until and sl.busy_until <= now:
                    sl.busy_until = None
        for uid, b in list(self.bookings.items()):
            if b.state == "held" and now >= b.expires:
                self._release(uid, strike=True)          # not started in 15 min: release + miss
            elif b.state == "charging" and now >= b.began + SESSION_S:
                self._release(uid)

    # ---- actions -------------------------------------------------------
    def book(self, uid, sid, slot_id, lat, lng, method="", ref=""):
        with self.lock:
            self._tick()
            now = self.clock()
            if uid in self.bookings:
                raise BookingError("You already have an active booking.")
            if self.strikes_today(uid) >= MAX_STRIKES:
                raise BookingError("Daily limit reached: 3 cancels or misses. Booking resets at midnight IST.")
            st = self.stations[sid]
            sl = self._slot(sid, slot_id)
            d = haversine(lat, lng, st["lat"], st["lng"])
            if d > RADIUS_KM:
                raise BookingError(f"You are {d:.1f} km away. Booking opens within {RADIUS_KM:g} km.")
            s = self.status(sl, now)
            if s in ("held", "charging"):
                raise BookingError("Someone just took this slot.")
            if s == "busy":
                raise BookingError("Too early: this slot frees in more than 15 min.")
            start = max(now, sl.busy_until or now)
            txn = dummy_gateway(method, ref, FEE)   # money is taken only after every rule has passed
            b = Booking(uid, sid, slot_id, start, start + HOLD_S, str(random.randint(1000, 9999)), txn=txn, method=method)
            sl.booking = self.bookings[uid] = b
            return b

    def cancel(self, uid):
        with self.lock:
            self._tick()
            if uid not in self.bookings:
                raise BookingError("No active booking.")
            self._release(uid, strike=True)

    def start(self, uid, code):
        with self.lock:
            self._tick()
            b, now = self.bookings.get(uid), self.clock()
            if not b or b.state != "held":
                raise BookingError("No held booking to start.")
            if now < b.start:
                raise BookingError("The previous session is still ending. Try again when the timer hits 00:00.")
            if code != b.code:
                b.tries += 1
                if b.tries >= MAX_CODE_TRIES:
                    self._release(uid, strike=True)
                    raise BookingError("Too many wrong codes. Booking released.")
                raise BookingError(f"Wrong code. {MAX_CODE_TRIES - b.tries} tries left.")
            b.state, b.began = "charging", now
            self._slot(b.sid, b.slot_id).busy_until = None

    def stop(self, uid):
        with self.lock:
            self._tick()
            if uid in self.bookings and self.bookings[uid].state == "charging":
                self._release(uid)

    # ---- read model ----------------------------------------------------
    def state(self, uid, lat, lng):
        with self.lock:
            self._tick()
            now, out = self.clock(), []
            for st in self.stations:
                slots = []
                for sl in st["slots"]:
                    s = self.status(sl, now)
                    mine = sl.booking is not None and sl.booking.uid == uid
                    slots.append(dict(id=sl.id, label=sl.label, status="mine" if mine else ("busy" if s in ("held", "charging") else s),
                                      secs=max(0, int(sl.busy_until - now)) if sl.busy_until else 0))
                out.append(dict({k: st[k] for k in ("id", "name", "area", "lat", "lng", "connector", "price")},
                                distance_km=round(haversine(lat, lng, st["lat"], st["lng"]), 2), slots=slots,
                                free=sum(x["status"] == "free" for x in slots)))
            out.sort(key=lambda s: s["distance_km"])
            b = self.bookings.get(uid)
            bk = b and dict(station=self.stations[b.sid]["name"], slot=self._slot(b.sid, b.slot_id).label, state=b.state,
                            code=b.code if b.state == "held" else None, to_start=max(0, int(b.start - now)),
                            to_expire=max(0, int(b.expires - now)), elapsed=int(now - b.began) if b.began else 0,
                            fee=FEE, txn=b.txn, method=b.method)
            return dict(stations=out, booking=bk, strikes=self.strikes_today(uid), max_strikes=MAX_STRIKES,
                        radius_km=RADIUS_KM, speed=self.speed, fee=FEE)
