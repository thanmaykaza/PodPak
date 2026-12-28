# REST API Design Guidelines

A REST API exposes resources at URLs and uses HTTP methods to act on them. Consistent design makes an API easier to learn and safer to use.

## Resources and methods

URLs should name resources with plural nouns, such as /users and /users/42, rather than verbs. GET reads a resource, POST creates one, PUT replaces a resource entirely, PATCH applies a partial update and DELETE removes it. GET, PUT and DELETE are idempotent: repeating the same request has the same effect as sending it once. POST is not idempotent, so APIs that create payments or orders often accept an Idempotency-Key header to make retries safe.

## Status codes

Use 200 OK for successful reads, 201 Created when a resource is created (with a Location header pointing to it), and 204 No Content for successful deletes. Use 400 Bad Request for malformed input, 401 Unauthorized when authentication is missing, 403 Forbidden when the caller is authenticated but not allowed, 404 Not Found for missing resources, 409 Conflict for state conflicts and 429 Too Many Requests when a client exceeds a rate limit. Server failures use 500-range codes.

## Pagination

Large collections should be paginated. Offset pagination with limit and offset parameters is simple but becomes slow and inconsistent on large, changing tables. Cursor pagination returns an opaque cursor pointing after the last item, which stays stable when rows are inserted and performs well at any depth.

## Versioning and errors

Breaking changes should be released under a new version, commonly in the URL path such as /v2/ or in a header. Error responses should use a consistent JSON body containing a machine-readable code and a human-readable message; RFC 9457 (Problem Details) defines a standard format for this.
