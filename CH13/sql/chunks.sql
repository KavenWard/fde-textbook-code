-- 正文代码块13-3（需要pgvector扩展；本配套代码未执行此脚本）
-- 示意：pgvector的向量列、近似索引与查询（以所装版本的文档为准）
CREATE TABLE chunks (chunk_id text PRIMARY KEY, doc_id text, version text,
    label text, status text, body text, embedding vector(1024));
CREATE INDEX ON chunks USING hnsw (embedding vector_cosine_ops)
       WITH (m = 16, ef_construction = 64);   -- 文档给出的默认值
SET hnsw.ef_search = 40;                      -- 查询时的搜索宽度（默认值）
SELECT chunk_id FROM chunks
 ORDER BY embedding <=> $1 LIMIT 30;     -- 须直接用距离运算符，升序，带LIMIT
-- 倒排分区索引：USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)
-- 查询时：SET ivfflat.probes = 10;
