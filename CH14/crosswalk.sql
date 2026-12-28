-- 正文代码块14-3
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE site_crosswalk (
    crosswalk_id  bigserial   PRIMARY KEY,
    source_system text        NOT NULL,   -- 来源系统
    source_key    text        NOT NULL,   -- 原始编号，保持原样
    canonical_id  text        NOT NULL,   -- 规范编号
    method        text        NOT NULL CHECK (method IN ('exact', 'probabilistic', 'manual')),
    match_weight  numeric,                -- 概率匹配的总权重
    confidence    numeric     NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    rule_version  text        NOT NULL,
    valid_during  tstzrange   NOT NULL CHECK (NOT isempty(valid_during)
        AND (lower_inf(valid_during) OR lower_inc(valid_during))
        AND (upper_inf(valid_during) OR NOT upper_inc(valid_during))), -- 有效期，半开区间
    reviewed_by   text,                   -- 人工审核人
    revoked_at    timestamptz,
    revoke_reason text,
    -- 同一来源编号在同一时期只能有一个有效的对应
    EXCLUDE USING gist (source_system WITH =, source_key WITH =,
                        valid_during WITH &&) WHERE (revoked_at IS NULL)
);
