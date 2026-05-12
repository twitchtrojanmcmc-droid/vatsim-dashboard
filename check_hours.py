from flask import Flask, render_template, request
import requests
import warnings
from datetime import datetime, timedelta

warnings.filterwarnings("ignore", category=DeprecationWarning)

app = Flask(__name__)

@app.route("/", methods=["GET"])
def home():

    cid = request.args.get("cid", "1626475")
    weeks_window = 13

    since = datetime.now() - timedelta(weeks=weeks_window)
    start_date = since.strftime("%Y-%m-%d")

    url = f"https://api.vatsim.net/api/ratings/{cid}/atcsessions/?start={start_date}"

    r = requests.get(url, headers={'Accept': 'application/json'})

    if r.status_code != 200:
        return f"Chyba API: {r.status_code}"

    data = r.json().get("results", [])

    for session in data:
        session["start_dt"] = datetime.fromisoformat(session["start"])

    groups = {
        "VATSIM Germany": {"prefixes": ("ED",), "min_hours": 3, "flag": "de"},
        "TRvACC": {"prefixes": ("ANK", "IST", "LT"), "min_hours": 10, "flag": "tr"},
        "VATSIM Egyptian vACC": {"prefixes": ("HE",), "min_hours": 2, "flag": "eg"},
        "Latvia vACC": {"prefixes": ("EV",), "min_hours": 3, "flag": "lv"},
        "Arabian vACC": {"prefixes": ("OO", "OM", "OT"), "min_hours": 3, "flag": "sa"},
        "VACC Czechia": {"prefixes": ("LK",), "min_hours": 3, "flag": "cz"},
        "vACC Slovakia": {"prefixes": ("LZ",), "min_hours": 1, "flag": "sk"},
        "Maghreb vACC": {"prefixes": ("GM", "DA", "DT"), "min_hours": 3, "flag": "ma"},
        "Khaleej vACC": {"prefixes": ("OK", "OB"), "min_hours": 3, "flag": "kw"},
        "VATSSA": {"prefixes": ("FA",), "min_hours": 3, "flag": "za"},
        "vZMA ARTCC": {"prefixes": ("TPA", "RSW", "PBI"), "min_hours": 3, "flag": "us"},
        "Vatsim North East Africa": {
            "prefixes": ("HS", "HJ", "HA", "HH", "HC", "HD"),
            "min_hours": 3,
            "flag": "eg"
        },
    }

    totals = {key: 0 for key in groups}

    for session in data:
        cs = session.get("callsign", "").upper()
        minutes = float(session.get("minutes_on_callsign", 0))

        for name, info in groups.items():
            if cs.startswith(info["prefixes"]):
                totals[name] += minutes
                break

    total_all_minutes = sum(totals.values())

    def future_expiry(sessions, prefixes, min_hours, window_weeks=12):

        relevant = [
            s for s in sessions
            if s["callsign"].upper().startswith(prefixes)
        ]

        times = [
            (s["start_dt"].date(), float(s["minutes_on_callsign"]))
            for s in relevant
        ]

        today = datetime.utcnow().date()
        end_day = today + timedelta(weeks=52)

        current_total = sum(
            m for d, m in times
            if today - timedelta(weeks=window_weeks) <= d <= today
        )

        if current_total / 60 < min_hours:
            return "Už nesplněno"

        current_day = today

        while current_day <= end_day:

            window_start = current_day - timedelta(weeks=window_weeks)

            total_minutes = sum(
                m for d, m in times
                if window_start <= d <= current_day
            )

            if total_minutes / 60 < min_hours:
                return current_day.strftime("%Y-%m-%d")

            current_day += timedelta(days=1)

        return "Splněno, nevyprší"

    results = []

    for name, info in groups.items():

        hours = totals[name] / 60

        percent = (
            (totals[name] / total_all_minutes * 100)
            if total_all_minutes > 0 else 0
        )

        status = hours >= info["min_hours"]

        expiry = future_expiry(
            data,
            info["prefixes"],
            info["min_hours"],
            weeks_window
        )

        results.append({
            "name": name,
            "flag": info.get("flag", ""),
            "hours": round(hours, 2),
            "percent": round(percent, 1),
            "minimum": info["min_hours"],
            "status": status,
            "expiry": expiry
        })

    # SORT OD NEJVÍC HODIN
    results.sort(key=lambda x: x["hours"], reverse=True)

    return render_template(
        "index.html",
        results=results,
        request=request
    )


if __name__ == "__main__":
    app.run(debug=True)