"""Lay danh sach duong dan tu chinh cac router cua ung dung (khong khoi dong, khong noi CSDL)."""
import json, sys, inspect
sys.path.insert(0, ".")
from fastapi.routing import APIRoute, APIWebSocketRoute
from app.routers import api, pages, stream, ws
from app.auth import current_user, page_user
rows = []
for name, rt, always in (("api.public", api.public, False), ("api.router", api.router, True), ("stream.router", stream.router, True), ("ws.router", ws.router, False), ("pages.router", pages.router, False), ("pages.docs_router", pages.docs_router, False)):
    for r in rt.routes:
        fn = r.endpoint
        sig = inspect.signature(fn)
        calls = [getattr(p.default, "dependency", None) for p in sig.parameters.values()]
        auth = "Có" if always or current_user in calls else ("Có (trang)" if page_user in calls else "Không")
        path = r.path
        if isinstance(r, APIWebSocketRoute):
            rows.append(dict(router=name, method="WS", path=path, fn=fn.__name__, doc=(fn.__doc__ or "").strip().split("\n")[0], auth="Có (kiểm tra trong hàm)", q=[], body=[]))
        else:
            q = [p.name for p in r.dependant.query_params]
            b = [getattr(getattr(p, "type_", None), "__name__", p.name) for p in r.dependant.body_params]
            for m in sorted(r.methods - {"HEAD"}):
                rows.append(dict(router=name, method=m, path=path, fn=fn.__name__, doc=(fn.__doc__ or "").strip().split("\n")[0], auth=auth, q=q, body=b))
json.dump(rows, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=0)
for x in rows:
    print(f"{x['router'][:12]:12s} {x['method']:6s} {x['path']:46s} {x['auth']:10s} {x['fn']:22s} q={','.join(x['q'])} b={','.join(x['body'])} | {x['doc'][:100]}")
print(len(rows))
