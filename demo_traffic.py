# Sends the evaluation questions to a running instance (fills the dashboard)
#
#   python demo_traffic.py http://localhost:5000
#   python demo_traffic.py https://your-app.onrender.com

import json
import sys
import time
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:5000").rstrip("/")


def post(path, payload):
    request = urllib.request.Request(BASE + path, json.dumps(payload).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def main():
    core = json.load(open("evaluation/test_queries.json"))
    extra = json.load(open("evaluation/e2e_queries.json"))
    questions = [q["question"] for q in core + extra["banking_queries"]]
    unavailable = [q["question"] for q in core + extra["banking_queries"] if q["type"] == "unavailable"]
    voice = [v["spoken"] for v in extra["voice_transcripts"]]

    sent = 0
    for i, text in enumerate(questions + unavailable):
        post("/api/ask", {"question": text, "session_id": f"demo-{i}"})
        sent += 1
        time.sleep(2.2)    # stays under the default rate limit of 30 requests per minute
    for i, text in enumerate(voice):
        post("/api/ask", {"question": text, "session_id": f"demo-voice-{i}", "input_mode": "voice"})
        sent += 1
        time.sleep(2.2)
    print(f"Sent {sent} questions to {BASE}")


if __name__ == "__main__":
    main()
