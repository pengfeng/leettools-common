These are different credentials for different Twitter/X API auth flows and use cases.

For the X API v2 endpoints used by `src/leettools/web/twitter`, the bearer token must come from a developer App attached to a Project. If it does not, X returns a `403 Client Forbidden` response that says the app must be attached to a Project.

**What each one is**

* **Consumer Key**
  Also called  **API Key** . It identifies your app.
* **Consumer Key Secret**
  Also called  **API Key Secret** . It is the private secret paired with the Consumer Key.
* **Access Token**
  A token representing a specific authorized account, usually a user account or sometimes your own app-owned account depending on how it was created.
* **Access Token Secret**
  The private secret paired with the Access Token.
* **Bearer Token**
  A token mainly used for  **app-only authentication** . It represents the application itself, not a specific user.

---

## The main difference

There are basically **two auth styles** here:

### 1. App-only auth

Uses:

* **Bearer Token**

This is for requests where your app acts as  **itself** , not on behalf of a user.

Typical use:

* reading public data
* search/read-only API calls that do not need a user context

Common header:

```http
Authorization: Bearer <bearerToken>
```

---

### 2. User-context auth

Uses:

* **Consumer Key**
* **Consumer Key Secret**
* **Access Token**
* **Access Token Secret**

This is for requests where your app acts  **on behalf of a specific Twitter/X account** .

Typical use:

* posting tweets/posts
* liking
* retweeting/reposting
* following/unfollowing
* reading or modifying account-specific data
* any endpoint that requires a signed user context

This is most commonly associated with **OAuth 1.0a** signing.

---

## How to think about them

A simple mental model:

* **Consumer Key / Secret** = your **application identity**
* **Access Token / Secret** = the **user identity + permission grant**
* **Bearer Token** = a simpler **application-only credential**

---

## When to use which

### Use the **Bearer Token** when:

* you only need app-level access
* the endpoint supports app-only auth
* you are doing public data reads

Example:

* search public posts
* get public user/profile info
* fetch public tweet/post details

### Use **Consumer Key + Consumer Secret + Access Token + Access Token Secret** when:

* you need user context
* you want to post or interact as an account
* the endpoint requires OAuth 1.0a user auth

Example:

* create a tweet/post
* delete your tweet/post
* like or retweet/repost
* access account resources tied to a user

---

## Why both app keys and access tokens exist

Because Twitter/X needs to know both:

* **which app** is making the request
* **which user** the app is acting for

So in user-context flows:

* app identity = consumer key/secret
* user authorization = access token/secret

---

## Security importance

Keep these secret:

* Consumer Key Secret
* Access Token Secret
* Bearer Token

Usually also keep private:

* Consumer Key
* Access Token

Do **not** expose them in frontend JavaScript or public repos. Put them in server-side environment variables.

---

## Practical examples

### Bearer token example

```bash
curl -H "Authorization: Bearer $BEARER_TOKEN" \
  "https://api.twitter.com/2/users/by/username/jack"
```

### OAuth 1.0a user context

For this, you usually do **not** manually build headers yourself unless you must. You use a library that signs the request with:

* consumer key
* consumer secret
* access token
* access token secret

Python libraries or Node libraries usually handle the signature generation.

---

## Very rough analogy

* **Consumer Key / Secret** = your app’s username/password
* **Access Token / Secret** = a user’s permission slip for your app
* **Bearer Token** = a simple app pass for app-only access

---

## One warning

Not every Twitter/X API endpoint accepts every auth type.
Even if you have all 5 values, the endpoint decides whether it wants:

* bearer auth
* OAuth 1.0a user auth
* sometimes OAuth 2.0 user context in newer flows

So the right credential depends on the specific endpoint you are calling.

If you want, I can also give you a  **table of which credentials are typically used for Twitter API v2 read vs write operations** , or a  **Python/Node example** .
