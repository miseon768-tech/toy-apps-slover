# step1 : 데이터 평탄화
import collections

from ortools.sat.python import cp_model


def flatten_data(data):
    rows = []
    task_count = 0
    for sj in data['scenarioJobs']:
        scenario_job_id = sj["id"]
        job = sj["job"]
        job_id = job["id"]
        for task in job["tasks"]:
            task_count += 1
            task_id = task["id"]
            tool_id = task["tool"]["id"] if task["tool"] else None
            # print(tool_id)
            seq = task["seq"]
            duration = task["duration"]

            rows.append({"id": scenario_job_id, "job_id": job_id, "task_id": task_id,
                         "tool_id": tool_id, "seq": seq, "duration": duration})
    rows.sort(key=lambda r: (r["job_id"], r["seq"]))
    print(f"flatten task count = {task_count}")
    return rows


# 스텝2-1, 작업으로 태스크 구룹화
def group_by_job(rows):
    jobs = collections.defaultdict(list)
    for row in rows:
        jobs[row["job_id"]].append(row)

    return jobs


# 스텝2-2, 작업으로 태스크 구룹화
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

    # 목적함수
    makespan = model.new_int_var(0, horizon, "makespan")
    model.add_max_equality(makespan, all_end)
    model.minimize(makespan)

    solver = cp_model.CpSolver()
    status = solver.solve(model)

    print(solver.status_name(status))
    print(horizon, solver.value(makespan))

    timeline = []
    timeline_count = 0
    for (job_id, task_id), (s_var, e_var, duration, tool_id) in var_map.items():
        timeline.append({"job_id": job_id, "task_id": task_id, "tool_id": tool_id, "start": solver.value(s_var),
                         "end": solver.value(e_var)})
        timeline_count += 1
        # print(job_id, task_id, solver.value(s_var), solver.value(e_var), duration, tool_id)
    print(f"timeline count= {timeline_count}")
    response = {"status": solver.status_name(status), "makespan": solver.value(makespan), "schedules": timeline}

    return response


if __name__ == '__main__':
    data = {'id': '2e96d1f9', 'description': '테스트 시뮬레이팅 시나리오', 'done': False, 'createdAt': '2026-01-13T15:39:48',
            'scenarioJobs': [{'id': 7,
                              'job': {'id': 'JB_BREAD_WHOLE', 'name': '통밀 식빵 제조', 'description': '통밀 반죽을 사용하는 식빵 생산 공정',
                                      'active': True, 'tasks': [
                                      {'id': 'TSK_BW_BAKE', 'seq': 5, 'name': '굽기', 'description': '데크 오븐에서 굽기',
                                       'tool': {'id': 'OVEN_DECK', 'name': '데크 오븐', 'description': '빵을 굽는 기본 오븐'},
                                       'duration': 3},
                                      {'id': 'TSK_BW_COOL', 'seq': 6, 'name': '식힘', 'description': '식힘 랙에서 냉각',
                                       'tool': {'id': 'COOKING_RACK', 'name': '식힘 랙', 'description': '구운 빵 냉각용 작업 공간'},
                                       'duration': 2},
                                      {'id': 'TSK_BW_MIX', 'seq': 1, 'name': '반죽', 'description': '스파이럴 반죽기로 통밀 반죽 혼합',
                                       'tool': {'id': 'MIXER_SPIRAL', 'name': '스파이럴 반죽기',
                                                'description': '대량 빵 반죽용 반죽기'}, 'duration': 3},
                                      {'id': 'TSK_BW_PACK', 'seq': 7, 'name': '포장', 'description': '완제품 포장',
                                       'tool': {'id': 'PACK_TABLE', 'name': '포장 작업대', 'description': '완제품 수작업 포장 설비'},
                                       'duration': 1}, {'id': 'TSK_BW_PROOF1', 'seq': 2, 'name': '1차 발효',
                                                        'description': '발효기에서 1차 발효(통밀, 시뮬용 과장 시간)',
                                                        'tool': {'id': 'PROOFER', 'name': '발효기',
                                                                 'description': '반죽 발효용 온습도 제어 설비'}, 'duration': 7},
                                      {'id': 'TSK_BW_PROOF2', 'seq': 4, 'name': '2차 발효',
                                       'description': '발효기에서 2차 발효(통밀, 시뮬용 과장 시간)',
                                       'tool': {'id': 'PROOFER', 'name': '발효기', 'description': '반죽 발효용 온습도 제어 설비'},
                                       'duration': 6}, {'id': 'TSK_BW_SHAPE', 'seq': 3, 'name': '분할/성형',
                                                        'description': '통밀 반죽 분할 및 성형/팬닝',
                                                        'tool': {'id': 'PACK_TABLE', 'name': '포장 작업대',
                                                                 'description': '완제품 수작업 포장 설비'}, 'duration': 2}]}},
                             {'id': 8,
                              'job': {'id': 'JB_BREAD_BASIC', 'name': '기본 식빵 제조', 'description': '일반 식빵 생산을 위한 표준 공정',
                                      'active': True, 'tasks': [
                                      {'id': 'TSK_BB_BAKE', 'seq': 5, 'name': '굽기', 'description': '데크 오븐에서 굽기',
                                       'tool': {'id': 'OVEN_DECK', 'name': '데크 오븐', 'description': '빵을 굽는 기본 오븐'},
                                       'duration': 3},
                                      {'id': 'TSK_BB_COOL', 'seq': 6, 'name': '식힘', 'description': '식힘 랙에서 냉각',
                                       'tool': {'id': 'COOKING_RACK', 'name': '식힘 랙', 'description': '구운 빵 냉각용 작업 공간'},
                                       'duration': 2},
                                      {'id': 'TSK_BB_MIX', 'seq': 1, 'name': '반죽', 'description': '스파이럴 반죽기로 반죽 혼합',
                                       'tool': {'id': 'MIXER_SPIRAL', 'name': '스파이럴 반죽기',
                                                'description': '대량 빵 반죽용 반죽기'}, 'duration': 2},
                                      {'id': 'TSK_BB_PACK', 'seq': 7, 'name': '포장', 'description': '완제품 포장',
                                       'tool': {'id': 'PACK_TABLE', 'name': '포장 작업대', 'description': '완제품 수작업 포장 설비'},
                                       'duration': 1},
                                      {'id': 'TSK_BB_PROOF1', 'seq': 2, 'name': '1차 발효', 'description': '발효기에서 1차 발효',
                                       'tool': {'id': 'PROOFER', 'name': '발효기', 'description': '반죽 발효용 온습도 제어 설비'},
                                       'duration': 6},
                                      {'id': 'TSK_BB_PROOF2', 'seq': 4, 'name': '2차 발효', 'description': '발효기에서 2차 발효',
                                       'tool': {'id': 'PROOFER', 'name': '발효기', 'description': '반죽 발효용 온습도 제어 설비'},
                                       'duration': 5},
                                      {'id': 'TSK_BB_SHAPE', 'seq': 3, 'name': '분할/성형', 'description': '반죽 분할 및 성형/팬닝',
                                       'tool': {'id': 'PACK_TABLE', 'name': '포장 작업대', 'description': '완제품 수작업 포장 설비'},
                                       'duration': 2}]}}, {'id': 9, 'job': {'id': 'JB_CAKE_CREAM', 'name': '크림 케이크 제조',
                                                                            'description': '생크림 데코레이션이 포함된 케이크 공정',
                                                                            'active': True, 'tasks': [
                        {'id': 'TSK_CC_ASSEMBLE', 'seq': 6, 'name': '조립/아이싱', 'description': '시트 슬라이스/충전 및 아이싱',
                         'tool': {'id': 'PACK_TABLE', 'name': '포장 작업대', 'description': '완제품 수작업 포장 설비'}, 'duration': 4},
                        {'id': 'TSK_CC_BAKE', 'seq': 3, 'name': '굽기', 'description': '컨벡션 오븐에서 굽기',
                         'tool': {'id': 'OVEN_CONVENTION', 'name': '컨벡션 오븐', 'description': '쿠키,소량 제품 굽기용 오븐'},
                         'duration': 3}, {'id': 'TSK_CC_COOL', 'seq': 4, 'name': '식힘', 'description': '식힘 랙에서 냉각',
                                          'tool': {'id': 'COOKING_RACK', 'name': '식힘 랙',
                                                   'description': '구운 빵 냉각용 작업 공간'}, 'duration': 3},
                        {'id': 'TSK_CC_CREAM', 'seq': 5, 'name': '크림 휘핑', 'description': '플래너터리 믹서로 생크림 휘핑',
                         'tool': {'id': 'MIXER_PLANETRAY', 'name': '플래너터리 믹서', 'description': '소량 반죽 및 크림 혼합용'},
                         'duration': 2}, {'id': 'TSK_CC_DECOR', 'seq': 7, 'name': '데코레이션', 'description': '데코레이션 마감',
                                          'tool': {'id': 'PACK_TABLE', 'name': '포장 작업대',
                                                   'description': '완제품 수작업 포장 설비'}, 'duration': 3},
                        {'id': 'TSK_CC_MIX', 'seq': 1, 'name': '배터 혼합', 'description': '플래너터리 믹서로 스폰지 배터 혼합',
                         'tool': {'id': 'MIXER_PLANETRAY', 'name': '플래너터리 믹서', 'description': '소량 반죽 및 크림 혼합용'},
                         'duration': 2}, {'id': 'TSK_CC_PACK', 'seq': 9, 'name': '포장', 'description': '완제품 포장',
                                          'tool': {'id': 'PACK_TABLE', 'name': '포장 작업대',
                                                   'description': '완제품 수작업 포장 설비'}, 'duration': 1},
                        {'id': 'TSK_CC_PAN', 'seq': 2, 'name': '팬닝', 'description': '팬 준비 및 배터 붓기',
                         'tool': {'id': 'PACK_TABLE', 'name': '포장 작업대', 'description': '완제품 수작업 포장 설비'}, 'duration': 1},
                        {'id': 'TSK_CC_SET', 'seq': 8, 'name': '세팅(대기)', 'description': '형태 안정화 대기(설비 점유 없음)',
                         'tool': None, 'duration': 4}]}}]}

    r = solve_job_schedule(data)
    # print(r)
