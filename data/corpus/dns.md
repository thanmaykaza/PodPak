# How DNS Works

The Domain Name System translates human-readable names such as example.com into IP addresses. It is a distributed, hierarchical database.

## Resolution

A client usually asks a recursive resolver, often run by an internet provider or a public service. If the answer is not cached, the resolver queries a root name server, which refers it to the name servers for the top-level domain such as .com, which in turn refer it to the authoritative name servers for the domain. The authoritative server returns the final answer, and the resolver caches it.

## Record types

An A record maps a name to an IPv4 address, and an AAAA record maps it to an IPv6 address. A CNAME record makes one name an alias for another name; a CNAME cannot coexist with other records at the same name, which is why it is not allowed at the zone apex. An MX record lists the mail servers for a domain along with a priority, where lower numbers are preferred. A TXT record holds arbitrary text and is used for domain verification and for email security policies such as SPF and DMARC. NS records name the authoritative servers for a zone.

## TTL

Each record has a time to live (TTL) in seconds that tells resolvers how long they may cache it. Lowering the TTL before changing a record shortens the time clients keep using the old value. Changes therefore appear to "propagate" gradually as cached copies expire.

## Transport and security

DNS queries traditionally use UDP on port 53, falling back to TCP for large responses. DNSSEC adds cryptographic signatures so resolvers can verify that answers were not tampered with. DNS over HTTPS (DoH) and DNS over TLS (DoT) encrypt queries to protect privacy.
