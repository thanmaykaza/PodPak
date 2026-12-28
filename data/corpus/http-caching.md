# HTTP Caching

HTTP caching lets browsers and shared caches reuse earlier responses instead of downloading them again. It reduces latency and server load.

## Cache-Control directives

The Cache-Control response header is the main way a server controls caching. The max-age directive gives the number of seconds a response stays fresh; for example, max-age=3600 means the response may be reused for one hour without contacting the server. The no-store directive tells every cache not to store the response at all, which is appropriate for sensitive data such as banking pages. The no-cache directive is often misunderstood: it does allow storing, but the cache must revalidate with the origin server before each reuse. The private directive restricts storage to the user's browser, while public allows shared caches such as CDNs to store the response. The s-maxage directive overrides max-age for shared caches only.

## Validation with ETags

When a cached response becomes stale, the client can revalidate instead of downloading the full body. The server sends an ETag header containing an opaque identifier for a specific version of the resource. On the next request the client sends that value in an If-None-Match header. If the resource has not changed, the server replies with status 304 Not Modified and an empty body, saving bandwidth. The older Last-Modified and If-Modified-Since headers work the same way but use timestamps with one-second resolution.

## Cache busting

Long max-age values are safe for static assets when file names include a content hash, such as app.3f9a2c.js. When the file changes, its name changes, so clients fetch the new version immediately. This technique is called cache busting or fingerprinting.
