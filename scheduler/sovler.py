# step1 : 데이터 평탄화
import collections

from ortools.sat.python import cp_model

# 스텝1 : 데이터 평탄화
def flatten_data(data):
    rows = []
    task_count = 0
    # print(data['scenarioJobs'])  # 스케쥴링 대상 작업들 출력
    for sj in data['scenarioJobs']: # 스케쥴링 대상 작업들 순회
        scenario_job_id = sj["id"] # 시나리오 작업 아이디
        job = sj["job"] # 작업 정보
        job_id = job["id"] # 작업 아이디

        # print(job_id) # 작업 아이디 출력
        for task in job["tasks"]: # 작업의 태스크들 순회
            task_count += 1 # 태스크 카운트 증가
            task_id = task["id"] # 태스크 아이디
            tool_id = task["tool"]["id"] if task["tool"] else None # 태스크에 사용되는 도구 아이디

            # print(tool_id) # 도구 아이디 출력
            seq = task["seq"] # 태스크 순서
            duration = task["duration"] # 태스크 소요 시간

            # 평탄화된 데이터로 변환 및 추가
            rows.append({"id": scenario_job_id, "job_id": job_id, "task_id": task_id,
                         "tool_id": tool_id, "seq": seq, "duration": duration})
    # 기능 : 정렬
    rows.sort(key=lambda r: (r["job_id"], r["seq"])) # 작업 아이디와 태스크 순서로 정렬
    print(f"flatten task count = {task_count}") # 평탄화된 태스크 카운트 출력
    return rows # 평탄화된 데이터 반환


# 스텝2-1, 작업으로 태스크 구룹화
def group_by_job(rows):
    jobs = collections.defaultdict(list)
    for row in rows:
        jobs[row["job_id"]].append(row)

    return jobs



def group_by_tool(rows):
    tools = collections.defaultdict(list)
    for row in rows:
        tools[row["tool_id"]].append(row)
    return tools


# 스텝3 : 스케쥴링
def solve_job_schedule(data: dict):
    """
    or-tools cpsat 모델로 스케쥴링 실행
    """
    rows = flatten_data(data)
    # print(rows[0])
    jobs = group_by_job(rows)
    job_ids = list(jobs.keys())
    tools = group_by_tool(rows)
    tool_ids = list(tools.keys())
    # 테스크 쪽 작업은 빠진 상황
    # print(tool_ids)
    horizon = sum(r["duration"] for r in rows)

    # 상황 설정
    model = cp_model.CpModel()
    var_map = {}
    all_end = []
    tool_intervals = collections.defaultdict(list)
    for job_id, tasks in jobs.items():
        # print(job_id, tasks)
        prev_end = None
        for idx, task in enumerate(tasks):
            # print(task)
            start = model.new_int_var(0, horizon, f"s_{job_id}_{task["seq"]}")
            end = model.new_int_var(0, horizon, f"e_{job_id}_{task["seq"]}")
            model.add(task["duration"] == end - start)

            if idx == 0:
                prev_end = end
            else:
                model.add(start >= prev_end)
                prev_end = end

            if task["tool_id"]:
                iv = model.new_interval_var(start, task["duration"], end, f"iv_{job_id}_{task["seq"]}")
                tool_intervals[task["tool_id"]].append(iv)
            var_map[(job_id, task["task_id"])] = (start, end, task["duration"], task["tool_id"])
            all_end.append(end)
    # cpsolver 가 사용해야될 변수들을 만들고, 바로 걸수 제약조건까지는 다 걸어둠.
    # 1. 한 task 의 end는 start + duration 으로 해달라
    # 2. 한 task 의 start 값은 그전 end 보다는 크게 해달라

    # 이제 추가할 제약이 툴이 동시 점유가 안되게 해달라고 설정해야 함
    for tool_id, intervals in tool_intervals.items():
        # print(tool_id)
        model.add_no_overlap(intervals)

    # 목적함수 뜻 : 전체 작업이 끝나는 시간을 최소화 해달라
    makespan = model.new_int_var(0, horizon, "makespan")
    model.add_max_equality(makespan, all_end)
    model.minimize(makespan)

    # 해결
    solver = cp_model.CpSolver()
    status = solver.solve(model)

    # 결과 출력
    print(solver.status_name(status))
    print(horizon, solver.value(makespan))

    # 결과 포맷팅
    timeline = []
    timeline_count = 0
    # print(var_map)
    for (job_id, task_id), (s_var, e_var, duration, tool_id) in var_map.items():
        timeline.append({"job_id": job_id, "task_id": task_id, "tool_id": tool_id, "start": solver.value(s_var),
                         "end": solver.value(e_var)})
        timeline_count += 1
        # print(job_id, task_id, solver.value(s_var), solver.value(e_var), duration, tool_id)
    print(f"timeline count= {timeline_count}")
    response = {"status": solver.status_name(status), "makespan": solver.value(makespan), "schedules": timeline}

    return response

