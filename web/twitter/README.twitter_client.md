# X / Twitter Feed Client

This package now uses the official Python XDK as its transport layer and exposes two feed-oriented entry points:

- `TwitterClient`: bearer-token reads for user lookup, follow graph lookup, user timelines, list timelines, and recent search.
- `TwitterStreamClient`: filtered-stream rule management plus filtered/sample stream consumption.

Set credentials in the environment:

```bash
export TWITTER_BEARER_TOKEN="your_bearer_token"
```

For list writes, also provide user-context auth. The client supports either:

```bash
export TWITTER_ACCESS_TOKEN="your_user_access_token"
```

or OAuth 1.0a credentials:

```bash
export TWITTER_CONSUMER_KEY="your_consumer_key"
export TWITTER_CONSUMER_SECRET="your_consumer_secret"
export TWITTER_ACCESS_TOKEN="your_access_token"
export TWITTER_ACCESS_TOKEN_SECRET="your_access_token_secret"
```

For list creation or other write operations, the developer App must have `Read and write`
or `Read, write, and Direct Messages` permission, and you must regenerate the access token
and access token secret after changing App permissions.

## Read Client

```python
from leettools.common.web.twitter import TwitterClient

client = TwitterClient.from_env()

user = client.get_user("OpenAI")
source_user, followed_users = client.get_following_by_username("OpenAI", limit=25)

timeline = client.user_posts(user.id, limit=10)
search = client.search_recent_posts("ai agents", limit=10)
list_timeline = client.list_posts("1234567890", limit=10)
```

`user_posts()`, `search_recent_posts()`, and `list_posts()` return `TwitterApiResult[list[TwitterPost]]`, which includes:

- `data`: parsed posts
- `includes`: resolved users/media
- `meta`: pagination metadata when X returns it
- `errors`: partial response errors

## Stream Client

```python
from leettools.common.web.twitter import TwitterStreamClient, TwitterStreamRule

stream = TwitterStreamClient.from_env()
stream.add_rules([TwitterStreamRule(value="from:OpenAI -is:retweet", tag="openai")])

for event in stream.iter_filtered(backfill_minutes=1):
    if event.post is None:
        continue
    print(event.post.id, event.post.full_text)
```

Rule helpers:

- `list_rules()`
- `add_rules(...)`
- `delete_rules(...)`
- `clear_rules()`
- `replace_rules(...)`

Stream helpers:

- `iter_filtered(...)`
- `subscribe_filtered(...)`
- `iter_sample(...)`
- `subscribe_sample(...)`

## CLI Smoke Tool

The example CLI is intentionally feed-focused:

```bash
python -m leettools.common.web.twitter.twitter_client_example stream --following-of OpenAI
python -m leettools.common.web.twitter.twitter_client_example stream-list --list-id 1234567890
python -m leettools.common.web.twitter.twitter_client_example stream-search --query "ai agents"
python -m leettools.common.web.twitter.twitter_client_example create-list-from-user-following "AI Feeds" OpenAI AnthropicAI
```

## Notes

- The preferred class names are `TwitterClient` and `TwitterStreamClient`.
- `TwitterApiClient` and `TwitterRealtimeSubscriber` remain as aliases for now.
- If X returns `reason=client-not-enrolled`, the bearer token belongs to an app without active API access.
