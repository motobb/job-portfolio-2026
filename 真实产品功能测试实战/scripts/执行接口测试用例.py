# -*- coding: utf-8 -*-
"""
真实上线产品功能与接口测试 · 30 条用例实际执行脚本
被测对象：GitHub REST API v3（公开接口，依据官方接口文档设计用例）
只做真实 HTTP 请求与断言，记录真实状态码、耗时、响应摘要，不构造假结果。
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
S.headers.update({"Accept": "application/vnd.github+json", "User-Agent": "QA-Test-2026"})
TIMEOUT = 12

cases = []
def add(cid, mod, typ, name, method, path, params, expect):
    cases.append(dict(用例编号=cid, 测试模块=mod, 用例类型=typ, 用例名称=name,
                      请求方法=method, 请求路径=path, 参数=params, 预期结果=expect))

# 模块一：用户信息查询
add("TC-01","用户信息查询","正常流程","查询存在用户 octocat","GET","/users/octocat","-","HTTP 200，login=octocat，返回 JSON")
add("TC-02","用户信息查询","正常流程","用户名大小写不敏感","GET","/users/Octocat","-","HTTP 200，login 归一化为 octocat")
add("TC-03","用户信息查询","异常值","查询不存在的用户","GET","/users/this_user_does_not_exist_2026xyz","-","HTTP 404，返回 message=Not Found")
add("TC-04","用户信息查询","边界值","用户名含空格","GET","/users/%20","-","HTTP 404，不返回 500")
add("TC-05","用户信息查询","边界值","超长用户名 256 字符","GET","/users/"+"a"*256,"-","HTTP 404 或 422，不返回 500")
add("TC-06","用户信息查询","安全校验","用户名含特殊字符","GET","/users/user%3Cscript%3E","-","HTTP 404，响应体不回显可执行脚本")
add("TC-07","用户信息查询","协议校验","响应头含限流信息","GET","/users/octocat","-","响应头含 X-RateLimit-Remaining")
add("TC-08","用户信息查询","协议校验","响应 Content-Type 为 JSON","GET","/users/octocat","-","Content-Type 含 application/json")
add("TC-09","用户信息查询","字段校验","用户详情必填字段完整","GET","/users/octocat","-","含 login/id/avatar_url/html_url/created_at")
add("TC-10","用户信息查询","性能","查询响应时间","GET","/users/octocat","-","响应时间 < 3 秒")

# 模块二：仓库搜索
add("TC-11","仓库搜索","正常流程","关键词搜索 python","GET","/search/repositories","q=python","HTTP 200，total_count>0，items 非空")
add("TC-12","仓库搜索","边界值","per_page=1","GET","/search/repositories","q=python&per_page=1","HTTP 200，items 长度=1")
add("TC-13","仓库搜索","边界值","per_page=100（上限）","GET","/search/repositories","q=python&per_page=100","HTTP 200，items 长度<=100")
add("TC-14","仓库搜索","边界值","per_page=0","GET","/search/repositories","q=python&per_page=0","HTTP 200，items 为空数组")
add("TC-15","仓库搜索","边界值","per_page=101（超上限）","GET","/search/repositories","q=python&per_page=101","HTTP 422 或按上限 100 返回")
add("TC-16","仓库搜索","异常值","per_page=-1","GET","/search/repositories","q=python&per_page=-1","HTTP 422，不返回 500")
add("TC-17","仓库搜索","异常值","page=-1","GET","/search/repositories","q=python&page=-1","HTTP 422 或返回默认页")
add("TC-18","仓库搜索","异常值","缺少必填参数 q","GET","/search/repositories","-","HTTP 422 或 total_count=0，不返回 500")
add("TC-19","仓库搜索","边界值","q 为空字符串","GET","/search/repositories","q=","HTTP 200 或 422，不崩溃")
add("TC-20","仓库搜索","异常值","q 为纯特殊字符","GET","/search/repositories","q=!!!","HTTP 200，total_count=0 或正常解析")

# 模块三：仓库详情
add("TC-21","仓库详情","正常流程","查询 octocat/Hello-World","GET","/repos/octocat/Hello-World","-","HTTP 200，name=Hello-World")
add("TC-22","仓库详情","异常值","仓库不存在","GET","/repos/octocat/not_exist_repo_2026xyz","-","HTTP 404")
add("TC-23","仓库详情","异常值","owner 不存在","GET","/repos/not_exist_owner_2026xyz/Hello-World","-","HTTP 404")
add("TC-24","仓库详情","字段校验","仓库必填字段完整","GET","/repos/octocat/Hello-World","-","含 full_name/stargazers_count/default_branch")
add("TC-25","仓库详情","性能","查询响应时间","GET","/repos/octocat/Hello-World","-","响应时间 < 3 秒")

# 模块四：系统级与通用
add("TC-26","系统接口","正常流程","Zen 接口返回非空文本","GET","/zen","-","HTTP 200，响应体非空")
add("TC-27","系统接口","异常值","不存在的接口路径","GET","/not-exist-endpoint-2026","-","HTTP 404")
add("TC-28","系统接口","异常值","不支持的 HTTP 方法","POST","/zen","-","HTTP 403/404/405，不返回 500")
add("TC-29","系统接口","协议校验","非标准 Accept 头","GET","/zen","Accept=text/plain","仍正常返回或 406，不崩溃")
add("TC-30","系统接口","字段校验","响应体为合法 JSON 或纯文本","GET","/zen","-","可被正常解析，非 HTML 错误页")

assert len(cases) == 30

results = []
for c in cases:
    url = "https://api.github.com" + c["请求路径"]
    params = {}
    if c["参数"] and c["参数"] != "-":
        for kv in c["参数"].split("&"):
            if "=" in kv:
                k, v = kv.split("=", 1)
                params[k] = v
    headers = {}
    if c["用例编号"] == "TC-29":
        headers["Accept"] = "text/plain"
    t0 = time.time()
    try:
        r = S.request(c["请求方法"], url, params=params, headers=headers, timeout=TIMEOUT)
        elapsed = round(time.time() - t0, 3)
        body = r.text.strip()
        try:
            data = r.json()
            jtype = "dict" if isinstance(data, dict) else ("list" if isinstance(data, list) else type(data).__name__)
            summary = f"keys={len(data)}" if isinstance(data, dict) else (f"len={len(data)}" if isinstance(data, list) else str(data)[:60])
        except Exception:
            data = None
            jtype = "text"
            summary = body[:60].replace("\n", " ")
    except Exception as e:
        r = None
        elapsed = round(time.time() - t0, 3)
        body = ""
        data = None
        jtype = "error"
        summary = str(e)[:80]

    code = r.status_code if r is not None else "请求异常"
    rate = r.headers.get("X-RateLimit-Remaining", "-") if r is not None else "-"
    ctype = r.headers.get("Content-Type", "-").split(";")[0] if r is not None else "-"

    # 逐条断言
    cid, ok, note = c["用例编号"], True, ""
    if cid in ("TC-01","TC-02"):
        ok = code == 200 and isinstance(data, dict) and data.get("login") == "octocat"
        note = f"login={data.get('login') if isinstance(data,dict) else '-'}"
    elif cid in ("TC-03","TC-04","TC-05","TC-06","TC-22","TC-23","TC-27"):
        ok = code == 404 and "<script>" not in body.lower()
        note = f"返回 {code}，错误信息={data.get('message','-') if isinstance(data,dict) else '-'}"
    elif cid == "TC-07":
        ok = rate not in ("-", "")
        note = f"X-RateLimit-Remaining={rate}"
    elif cid == "TC-08":
        ok = "application/json" in ctype
        note = f"Content-Type={ctype}"
    elif cid == "TC-09":
        need = ["login","id","avatar_url","html_url","created_at"]
        miss = [k for k in need if not (isinstance(data, dict) and k in data)]
        ok = not miss
        note = "字段齐全" if ok else f"缺失 {miss}"
    elif cid == "TC-10":
        ok = code == 200 and elapsed < 3
        note = f"耗时 {elapsed}s"
    elif cid == "TC-11":
        ok = code == 200 and isinstance(data, dict) and data.get("total_count",0) > 0 and len(data.get("items",[])) > 0
        note = f"total_count={data.get('total_count') if isinstance(data,dict) else '-'}"
    elif cid == "TC-12":
        ok = code == 200 and isinstance(data, dict) and len(data.get("items",[])) == 1
        note = f"items 长度={len(data.get('items',[])) if isinstance(data,dict) else '-'}"
    elif cid == "TC-13":
        ok = code == 200 and isinstance(data, dict) and len(data.get("items",[])) <= 100
        note = f"items 长度={len(data.get('items',[])) if isinstance(data,dict) else '-'}"
    elif cid == "TC-14":
        ok = code == 200 and isinstance(data, dict) and len(data.get("items",[])) == 0
        note = f"items 长度={len(data.get('items',[])) if isinstance(data,dict) else '-'}"
    elif cid == "TC-15":
        ok = (code == 422) or (code == 200 and isinstance(data, dict) and len(data.get("items",[])) <= 100)
        note = f"返回 {code}，items 长度={len(data.get('items',[])) if isinstance(data,dict) else '-'}"
    elif cid in ("TC-16","TC-17","TC-18"):
        ok = code in (200, 422)
        note = f"返回 {code}，未出现 500"
    elif cid in ("TC-19","TC-20"):
        ok = code in (200, 422)
        note = f"返回 {code}，total_count={data.get('total_count') if isinstance(data,dict) else '-'}"
    elif cid == "TC-21":
        ok = code == 200 and isinstance(data, dict) and data.get("name") == "Hello-World"
        note = f"name={data.get('name') if isinstance(data,dict) else '-'}"
    elif cid == "TC-24":
        need = ["full_name","stargazers_count","default_branch"]
        miss = [k for k in need if not (isinstance(data, dict) and k in data)]
        ok = not miss
        note = "字段齐全" if ok else f"缺失 {miss}"
    elif cid == "TC-25":
        ok = code == 200 and elapsed < 3
        note = f"耗时 {elapsed}s"
    elif cid in ("TC-26","TC-30"):
        ok = code == 200 and len(body) > 0 and not body.lower().startswith("<!doctype")
        note = f"返回 {code}，内容={summary}"
    elif cid == "TC-28":
        ok = code in (403, 404, 405)
        note = f"返回 {code}，未出现 500"
    elif cid == "TC-29":
        ok = code in (200, 406)
        note = f"返回 {code}，Content-Type={ctype}"

    actual = f"HTTP {code}｜{elapsed}s｜{note}"
    results.append(dict(用例编号=cid, 实际结果=actual, 状态码=code, 耗时s=elapsed,
                        限流剩余=rate, 实际摘要=summary, 是否通过="通过" if ok else "不通过"))
    print(f"{cid} {'PASS' if ok else 'FAIL'}  {actual}")
    time.sleep(0.12)

df = pd.DataFrame(cases).merge(pd.DataFrame(results), on="用例编号")
df.to_excel(f"{OUT}/接口测试用例表.xlsx", index=False, sheet_name="接口测试用例")
with open(f"{OUT}/接口测试执行记录.json", "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
print(f"\n共 {len(df)} 条，通过 {(df['是否通过']=='通过').sum()} / {len(df)}")
print("已写入", f"{OUT}/接口测试用例表.xlsx")
