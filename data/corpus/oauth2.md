# OAuth 2.0 and OpenID Connect

OAuth 2.0 is an authorization framework that lets an application access a user's resources at another service without learning the user's password. The user grants permission, and the application receives an access token limited to specific scopes.

## Roles

There are four roles. The resource owner is the user. The client is the application requesting access. The authorization server authenticates the user and issues tokens. The resource server hosts the protected API and accepts access tokens.

## Authorization code flow with PKCE

The recommended flow for web, mobile and single-page apps is the authorization code flow with PKCE (Proof Key for Code Exchange). The client creates a random code_verifier and sends its SHA-256 hash, the code_challenge, when redirecting the user to the authorization server. After the user approves, the client receives a short-lived authorization code and exchanges it for tokens, proving possession by sending the original code_verifier. PKCE prevents an attacker who intercepts the authorization code from redeeming it. The older implicit flow, which returned tokens directly in the redirect URL, is no longer recommended.

## Tokens

Access tokens are short-lived credentials sent in the Authorization: Bearer header. Refresh tokens are longer-lived and are used to obtain new access tokens without asking the user to log in again; they must be stored securely. The state parameter protects against cross-site request forgery during the redirect.

## OpenID Connect

OAuth 2.0 is about authorization, not authentication. OpenID Connect (OIDC) adds an authentication layer: requesting the openid scope returns an ID token, a signed JSON Web Token (JWT) containing claims about the user such as sub (a stable user identifier), email and the issuer.
