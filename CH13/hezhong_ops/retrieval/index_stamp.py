# 正文代码块13-5　索引版本戳
import hashlib, json

def make_stamp(embed_model, dim, chunk_cfg, lexical_cfg, index_cfg, embed_cfg=None):
    """把影响检索结果的配置固定成一条版本戳。"""
    body = dict(embed_model=embed_model, dim=dim, chunk=chunk_cfg,
                lexical=lexical_cfg, index=index_cfg, embed=embed_cfg or {})
    raw = json.dumps(body, sort_keys=True).encode()
    body["digest"] = hashlib.sha1(raw).hexdigest()[:12]
    return body

def check_stamp(index_stamp, runtime_stamp):
    """服务启动与每次重建后调用；返回不一致的项，空列表表示一致。"""
    return [k for k in sorted(index_stamp.keys() | runtime_stamp.keys())
            if index_stamp.get(k) != runtime_stamp.get(k)]
