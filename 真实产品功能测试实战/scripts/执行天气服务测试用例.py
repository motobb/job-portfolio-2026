# -*- coding: utf-8 -*-
"""
真实上线产品功能测试 · 模块 C：Open-Meteo 天气服务 /v1/forecast
30 条用例实际执行，真实 HTTP 请求、真实状态码与响应字段，不构造假结果。
"""
import json
import time
import os
import requests
import pandas as pd

BASE = r"E:/工作项目/真实产品功能测试实战"
OUT = f"{BASE}/output"
os.makedirs(OUT, exist_ok=True)

S = requests.Session()
S.headers.update({"User-Agent": "QA-Test-2026"})
URL = "https://api.open-meteo.com/v1/forecast"
SZ = {"latitude": 22.54, "longitude": 114.06}

cases = []
def add(cid, mod, typ, name, params, expect):
    cases.append(dict(用例编号=cid, 测试模块=mod, 用例类型=typ, 用例名称=name,
                      请求参数=json.dumps(params, ensure_ascii=False), 预期结果=expect, _params=params, _expect=expect))

add("TC-31","基础查询","正常流程","深圳坐标查询当前温度",{**SZ,"current":"temperature_2m"},"HTTP 200，current.temperature_2m 存在")
add("TC-32","基础查询","正常流程","北京坐标查询当前温度",{"latitude":39.90,"longitude":116.40,"current":"temperature_2m"},"HTTP 200，返回北京附近坐标与当前温度")
add("TC-33","基础查询","正常流程","默认时区返回",{**SZ,"current":"temperature_2m"},"HTTP 200，timezone=GMT")
add("TC-34","基础查询","正常流程","指定中国时区",{**SZ,"current":"temperature_2m","timezone":"Asia/Shanghai"},"HTTP 200，timezone=Asia/Shanghai")
add("TC-35","单位与字段","正常流程","温度单位切换华氏",{**SZ,"current":"temperature_2m","temperature_unit":"fahrenheit"},"HTTP 200，current_units.temperature_2m=°F")
add("TC-36","单位与字段","正常流程","风速单位切换 m/s",{**SZ,"current":"wind_speed_10m","windspeed_unit":"ms"},"HTTP 200，current_units.wind_speed_10m=m/s")
add("TC-37","逐日预报","正常流程","查询最高最低温",{**SZ,"daily":"temperature_2m_max,temperature_2m_min"},"HTTP 200，daily 含最高温与最低温数组")
add("TC-38","逐日预报","正常流程","当前天气与逐日同时查询",{**SZ,"current":"temperature_2m","daily":"temperature_2m_max"},"HTTP 200，current 与 daily 均存在")
add("TC-39","逐日预报","边界值","forecast_days=1",{**SZ,"daily":"temperature_2m_max","forecast_days":1},"HTTP 200，daily.time 长度=1")
add("TC-40","逐日预报","边界值","forecast_days=7",{**SZ,"daily":"temperature_2m_max","forecast_days":7},"HTTP 200，daily.time 长度=7")
add("TC-41","逐日预报","边界值","forecast_days=16（文档上限）",{**SZ,"daily":"temperature_2m_max","forecast_days":16},"HTTP 200 或 400，不返回 500")
add("TC-42","逐日预报","异常值","forecast_days=17（超上限）",{**SZ,"daily":"temperature_2m_max","forecast_days":17},"HTTP 400，明确报错，不返回 500")
add("TC-43","逐日预报","边界值","forecast_days=0",{**SZ,"daily":"temperature_2m_max","forecast_days":0},"HTTP 400 或 200，不崩溃")
add("TC-44","历史与区间","正常流程","past_days=1",{**SZ,"daily":"temperature_2m_max","past_days":1},"HTTP 200，daily.time 长度=8（含过去1天+7天预报）")
add("TC-45","历史与区间","边界值","past_days=92（文档上限）",{**SZ,"daily":"temperature_2m_max","past_days":92},"HTTP 200 或 400，不返回 500")
add("TC-46","历史与区间","异常值","past_days=93（超上限）",{**SZ,"daily":"temperature_2m_max","past_days":93},"HTTP 400，明确报错")
add("TC-47","历史与区间","正常流程","指定起止日期查历史",{**SZ,"daily":"temperature_2m_max","start_date":"2026-01-01","end_date":"2026-01-03"},"HTTP 200，daily.time 长度=3")
add("TC-48","历史与区间","异常值","开始日期晚于结束日期",{**SZ,"daily":"temperature_2m_max","start_date":"2026-01-10","end_date":"2026-01-01"},"HTTP 400，明确报错")
add("TC-49","历史与区间","异常值","非法日期格式",{**SZ,"daily":"temperature_2m_max","start_date":"2026-13-40"},"HTTP 400，明确报错")
add("TC-50","参数校验","异常值","缺失必填 latitude",{"longitude":114.06,"current":"temperature_2m"},"HTTP 400，提示缺少 latitude")
add("TC-51","参数校验","异常值","缺失必填 longitude",{"latitude":22.54,"current":"temperature_2m"},"HTTP 400，提示缺少 longitude")
add("TC-52","参数校验","边界值","latitude=90",{"latitude":90,"longitude":114.06,"current":"temperature_2m"},"HTTP 200 或 400，不返回 500")
add("TC-53","参数校验","边界值","latitude=-90",{"latitude":-90,"longitude":114.06,"current":"temperature_2m"},"HTTP 200 或 400，不返回 500")
add("TC-54","参数校验","异常值","latitude=91（超界）",{"latitude":91,"longitude":114.06,"current":"temperature_2m"},"HTTP 400，明确报错")
add("TC-55","参数校验","边界值","longitude=180",{"latitude":22.54,"longitude":180,"current":"temperature_2m"},"HTTP 200 或 400，不返回 500")
add("TC-56","参数校验","异常值","longitude=-181（超界）",{"latitude":22.54,"longitude":-181,"current":"temperature_2m"},"HTTP 400，明确报错")
add("TC-57","参数校验","异常值","非法 current 字段",{**SZ,"current":"not_a_real_field"},"HTTP 400，明确报错")
add("TC-58","参数校验","异常值","非法 timezone",{**SZ,"current":"temperature_2m","timezone":"Mars/Olympus"},"HTTP 400，明确报错")
add("TC-59","性能","性能","正常查询响应时间",{**SZ,"current":"temperature_2m"},"HTTP 200，响应时间 < 3 秒")
add("TC-60","响应校验","字段校验","响应核心字段完整",{**SZ,"current":"temperature_2m"},"含 latitude/longitude/generationtime_ms/timezone/current_units/current")

# 逐条真实执行
results = []
for c in cases:
    t0 = time.time()
    try:
        r = S.get(URL, params=c["_params"], timeout=12)
        elapsed = round(time.time() - t0, 3)
        try:
            data = r.json()
            if isinstance(data, dict):
                note = "keys=" + ",".join(list(data.keys())[:6])
                if "current" in data and isinstance(data["current"], dict):
                    note += f"｜temp={data['current'].get('temperature_2m')}"
                if "daily" in data and isinstance(data["daily"], dict) and "time" in data["daily"]:
                    note += f"｜daily_len={len(data['daily']['time'])}"
                if "reason" in data:
                    note = str(data["reason"])[:90]
            else:
                note = str(data)[:90]
        except Exception:
            note = r.text[:90].replace("\n", " ")
    except Exception as e:
        r = None
        elapsed = round(time.time() - t0, 3)
        data = None
        note = str(e)[:90]

    code = r.status_code if r is not None else "请求异常"
    cid = c["用例编号"]
    ok, detail = True, ""
    if cid in ("TC-31","TC-32"):
        ok = code == 200 and isinstance(data, dict) and isinstance(data.get("current"), dict) and "temperature_2m" in data["current"]
        detail = f"当前温度={data['current'].get('temperature_2m') if isinstance(data,dict) and isinstance(data.get('current'),dict) else '-'}"
    elif cid == "TC-33":
        ok = code == 200 and isinstance(data, dict) and data.get("timezone") == "GMT"
        detail = f"timezone={data.get('timezone') if isinstance(data,dict) else '-'}"
    elif cid == "TC-34":
        ok = code == 200 and isinstance(data, dict) and data.get("timezone") == "Asia/Shanghai"
        detail = f"timezone={data.get('timezone') if isinstance(data,dict) else '-'}"
    elif cid == "TC-35":
        ok = code == 200 and isinstance(data, dict) and data.get("current_units",{}).get("temperature_2m") == "°F"
        detail = f"单位={data.get('current_units',{}).get('temperature_2m') if isinstance(data,dict) else '-'}"
    elif cid == "TC-36":
        ok = code == 200 and isinstance(data, dict) and data.get("current_units",{}).get("wind_speed_10m") == "m/s"
        detail = f"单位={data.get('current_units',{}).get('wind_speed_10m') if isinstance(data,dict) else '-'}"
    elif cid == "TC-37":
        ok = code == 200 and isinstance(data, dict) and "temperature_2m_max" in data.get("daily",{}) and "temperature_2m_min" in data.get("daily",{})
        detail = f"daily 字段={list(data.get('daily',{}).keys()) if isinstance(data,dict) else '-'}"
    elif cid == "TC-38":
        ok = code == 200 and isinstance(data, dict) and "current" in data and "daily" in data
        detail = "current 与 daily 均返回"
    elif cid == "TC-39":
        n = len(data.get("daily",{}).get("time",[])) if isinstance(data,dict) and isinstance(data.get("daily"),dict) else -1
        ok = code == 200 and n == 1
        detail = f"daily_len={n}"
    elif cid == "TC-40":
        n = len(data.get("daily",{}).get("time",[])) if isinstance(data,dict) and isinstance(data.get("daily"),dict) else -1
        ok = code == 200 and n == 7
        detail = f"daily_len={n}"
    elif cid in ("TC-41","TC-45","TC-52","TC-53","TC-55","TC-43"):
        ok = code in (200, 400)
        detail = f"返回 {code}，未出现 500"
    elif cid in ("TC-42","TC-46","TC-48","TC-49","TC-50","TC-51","TC-54","TC-56","TC-57","TC-58"):
        ok = code == 400
        detail = f"返回 {code}，{note[:70]}"
    elif cid == "TC-44":
        n = len(data.get("daily",{}).get("time",[])) if isinstance(data,dict) and isinstance(data.get("daily"),dict) else -1
        ok = code == 200 and n == 8
        detail = f"daily_len={n}"
    elif cid == "TC-47":
        n = len(data.get("daily",{}).get("time",[])) if isinstance(data,dict) and isinstance(data.get("daily"),dict) else -1
        ok = code == 200 and n == 3
        detail = f"daily_len={n}"
    elif cid == "TC-59":
        ok = code == 200 and elapsed < 3
        detail = f"耗时 {elapsed}s"
    elif cid == "TC-60":
        need = ["latitude","longitude","generationtime_ms","timezone","current_units","current"]
        miss = [k for k in need if not (isinstance(data, dict) and k in data)]
        ok = code == 200 and not miss
        detail = "字段齐全" if ok else f"缺失 {miss}"

    results.append(dict(用例编号=cid, 状态码=code, 耗时s=elapsed, 预期结果=c["_expect"],
                        实际结果=f"HTTP {code}｜{elapsed}s｜{detail}",
                        是否通过="通过" if ok else "不通过", 响应摘要=note))
    print(f"{cid} {'PASS' if ok else 'FAIL'}  HTTP {code}  {elapsed}s  {detail}")
    time.sleep(0.08)

df = pd.DataFrame([{k:v for k,v in c.items() if not k.startswith("_")} for c in cases]).merge(
    pd.DataFrame(results)[["用例编号","实际结果","状态码","耗时s","是否通过","响应摘要"]], on="用例编号")
df.to_excel(f"{OUT}/天气服务测试用例表.xlsx", index=False, sheet_name="天气服务测试用例")
with open(f"{OUT}/天气服务执行记录.json", "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
print(f"\n共 {len(df)} 条，通过 {(df['是否通过']=='通过').sum()} / {len(df)}")
print("不通过:", df[df["是否通过"]=="不通过"][["用例编号","用例名称","实际结果"]].to_dict("records"))
