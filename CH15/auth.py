# 令牌声明校验：签名已由JWT库按颁发者的公钥验证，这里只检查声明
class AuthError(Exception):
    def __init__(self, status, error, scope=None):
        self.status, self.error, self.scope = status, error, scope
 
def check_claims(claims, issuer, audience, now, need_scope):
    aud = claims.get("aud", [])
    aud = [aud] if isinstance(aud, str) else aud
    if claims.get("iss") != issuer or not isinstance(aud, list) or audience not in aud:
        raise AuthError(401, "invalid_token")      # 不是发给本服务器的令牌
    if claims.get("exp", 0) <= now or claims.get("nbf", now) > now or not claims.get("sub"):
        raise AuthError(401, "invalid_token")      # 已过期、尚未生效或缺少主体
    granted = set(claims.get("scope", "").split())
    if need_scope not in granted:
        raise AuthError(403, "insufficient_scope", need_scope)
    return {"caller": claims["sub"], "scopes": granted}
 
def challenge(err, metadata_url):
    h = f'Bearer resource_metadata="{metadata_url}"'
    if err.status == 403:
        h = f'Bearer error="insufficient_scope", scope="{err.scope}", ' \
            f'resource_metadata="{metadata_url}"'
    return {"status": err.status, "WWW-Authenticate": h}
