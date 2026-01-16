import time

from flask import Flask, request
from scheduler.sovler import solve_job_schedule as solve_job

app = Flask(__name__)


@app.route('/api/health', methods=['GET'])
def handle_health():
    return {"status": "ok"}


@app.route('/api/solve', methods=['POST'])
def handle_solve():  # put application's code here
    data = request.get_json();
    # print(data)
    response = solve_job(data)

    time.sleep(len(response["schedules"]) / 7)
    return response


if __name__ == '__main__':
    app.run(host="0.0.0.0")
