# PostgreSQL Indexes

An index is a separate data structure that lets PostgreSQL find rows without scanning the whole table. Indexes speed up reads but slow down writes, because every insert and update must also update each index.

## B-tree

B-tree is the default index type, created by a plain CREATE INDEX statement. It supports equality and range comparisons such as =, <, >, BETWEEN and sorting with ORDER BY. A multicolumn B-tree index on (a, b) can be used for queries that filter on a alone or on both a and b, but generally not on b alone, because the index is sorted by the leading column first.

## GIN and GiST

GIN (Generalized Inverted Index) indexes map each element to the rows that contain it. They are the usual choice for full-text search on tsvector columns, for JSONB containment queries with the @> operator, and for array membership. GiST indexes support geometric data, ranges and nearest-neighbor searches.

## Partial and expression indexes

A partial index covers only rows matching a WHERE clause, for example CREATE INDEX ON orders (created_at) WHERE status = 'pending'. It is smaller and faster when queries always include that condition. An expression index stores the result of an expression, such as lower(email), so a query filtering on lower(email) can use it.

## Checking query plans

The EXPLAIN command shows the plan PostgreSQL chooses, and EXPLAIN ANALYZE actually runs the query and reports real timing and row counts. A Seq Scan on a large table in a frequent query is a common sign that an index is missing. Creating an index with CREATE INDEX CONCURRENTLY avoids blocking writes on a busy table, at the cost of a slower build.
