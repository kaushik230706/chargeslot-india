# ChargeSlot India

**A Smart EV Charging Station Locator and Slot Booking System with Proximity-Based Reservation, Booking-Fee Payment and Code-Verified Charging.**

Find. Book. Charge. A working prototype (Python + Flask) with a Google Map of sample charging stations in Hyderabad and a dummy UPI/card payment step.

## Booking rules
- Book only within **2 km** of the station (checked on the server).
- Pay a **Rs 20 booking fee** (dummy gateway) to confirm. It is adjusted in the charging bill, and not refunded on a cancel or miss. Money is taken only after every rule has passed.
- A booked slot is held for **15 minutes**. If charging has not started, it is **released immediately** and counts as a miss.
- Book ahead only when the slot frees up within the next 15 minutes.
- A 4-digit code is shown after booking; enter it at the charger to start charging (5 wrong tries releases the booking).
- Max **3 cancels or misses per day** (resets at midnight IST).
- One active booking per user. Bookings run under a lock, so two drivers cannot take the same slot.

## Run it
```bash
pip install -r requirements.txt
python app.py              # open http://127.0.0.1:5000
```
Quick demo of the 15 minute release: `DEMO_SPEED=60 python app.py` (1 real second = 1 minute).
On Windows PowerShell set variables like this: `$env:DEMO_SPEED=60`.

## Google Maps (optional but recommended)
1. In Google Cloud Console create a project and enable **Maps JavaScript API** (billing must be enabled; Google gives a monthly free usage credit, so set a budget alert).
2. Create an API key and restrict it to `http://127.0.0.1:5000/*` and `http://localhost:5000/*`.
3. Run with the key in an environment variable (never commit it to GitHub):
```bash
export GOOGLE_MAPS_API_KEY="your-key"     # Windows PowerShell: $env:GOOGLE_MAPS_API_KEY="your-key"
python app.py
```
Without a key, the app automatically shows the free OpenStreetMap map instead. You can also force it with `/?map=osm`.

## Dummy payment (test mode)
No real money is used. UPI: any `name@bank` works, `name@fail` is declined. Card: `4242 4242 4242 4242` succeeds, `4000 0000 0000 0002` is declined. See `dummy_gateway()` in `booking.py`. To go live, replace it with a real gateway such as Razorpay (it has a test mode with the same flow).

## Structure
- `booking.py`: booking engine with all rules (distance, hold timer, strikes, payment, code check)
- `app.py`: Flask server and JSON API (`/api/state`, `/api/book`, `/api/cancel`, `/api/start`, `/api/stop`)
- `templates/index.html`: map UI (Google Maps, OpenStreetMap fallback)

## Limitations (it is a prototype)
Sample stations and simulated sessions, data kept in memory, no login, no real payments or charger hardware.

## Future work
Real charger integration (OCPP), user accounts, a real payment gateway and refunds, SMS for the code, a database, an Android/iOS app.
