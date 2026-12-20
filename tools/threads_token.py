#!/usr/bin/env python3
"""Save your Threads access token safely. Run it yourself in Terminal.

  python3 tools/threads_token.py           save a new token (from Meta's "Generate access token")
  python3 tools/threads_token.py refresh   renew the saved token for another 60 days

What it does:
  1. asks for the token, and the Threads app secret, with hidden typing
  2. if the token is a 1-hour one, swaps it for a 60-day one using the app secret
  3. checks that the token works and shows which account it posts as
  4. saves it in your Mac's Keychain and as the GitHub secret THREADS_ACCESS_TOKEN

The token and the secret are never printed, written to a file, or sent anywhere
except Meta (to check/swap them) and your own GitHub repo (as a secret).
"""
import datetime as dt
import getpass
import json
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REPO = "clydemendes/threads-queue"
GRAPH = "https://graph.threads.com"
KEYCHAIN = ("threads-autopost", "access_token")
INFO = Path(__file__).resolve().parent.parent / "token-info.json"   # dates only, no token


def get(url, params, secret_values):
    try:
        with urllib.request.urlopen(f"{url}?{urllib.parse.urlencode(params)}", timeout=60) as r:
            return json.load(r), None
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="replace")
        for s in secret_values:
            msg = msg.replace(s, "***")
        return None, msg


def check(token):
    data, err = get(f"{GRAPH}/v1.0/me", {"fields": "id,username", "access_token": token}, [token])
    if err:
        sys.exit(f"That token doesn't work: {err}")
    return data


def save(token, expires_in=None):
    subprocess.run(["security", "add-generic-password", "-U", "-s", KEYCHAIN[0], "-a", KEYCHAIN[1], "-w", token],
                   check=True, capture_output=True)
    print("Saved in your Mac's Keychain.")
    r = subprocess.run(["gh", "secret", "set", "THREADS_ACCESS_TOKEN", "--repo", REPO],
                       input=token, text=True, capture_output=True)
    if r.returncode == 0:
        print(f"Saved as the GitHub secret THREADS_ACCESS_TOKEN in {REPO}.")
    else:
        print(f"Could not save the GitHub secret yet ({r.stderr.strip()}). Run this again once the repo exists.")
    now = dt.datetime.now().astimezone()
    days = (expires_in or 60 * 86400) / 86400
    INFO.write_text(json.dumps({
        "saved_at": now.isoformat(timespec="minutes"),
        "expires_about": (now + dt.timedelta(days=days)).date().isoformat(),
        "refresh_after": (now + dt.timedelta(days=1)).date().isoformat(),
    }, indent=2) + "\n")
    print(f"Token is good until about {(now + dt.timedelta(days=days)):%B %d, %Y}. "
          f"Renew it before then with: python3 tools/threads_token.py refresh")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "refresh":
        r = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN[0], "-a", KEYCHAIN[1], "-w"],
                           capture_output=True, text=True)
        old = r.stdout.strip()
        if not old:
            sys.exit("No saved token to refresh. Run without 'refresh' first.")
        data, err = get(f"{GRAPH}/refresh_access_token",
                        {"grant_type": "th_refresh_token", "access_token": old}, [old])
        if err:
            sys.exit(f"Refresh failed: {err}")
        acct = check(data["access_token"])
        print(f"Refreshed. Posting as @{acct['username']}.")
        return save(data["access_token"], data.get("expires_in"))

    token = getpass.getpass("Paste the access token (typing is hidden), then press Return: ").strip()
    if not token:
        sys.exit("No token entered.")
    secret = getpass.getpass("Now just press Return. (Meta's 'Generate Access Token' button already gives a 60-day token.) ").strip()
    expires_in = None
    if secret:
        data, err = get(f"{GRAPH}/access_token",
                        {"grant_type": "th_exchange_token", "client_secret": secret, "access_token": token},
                        [token, secret])
        if data and data.get("access_token"):
            token, expires_in = data["access_token"], data.get("expires_in")
            print("Swapped for a 60-day token.")
        else:
            print("Kept the token as it is (Meta says it is already a 60-day one).")
    else:
        pass  # tokens from the Generate Access Token button are already long-lived
    acct = check(token)
    print(f"Token works: it posts as @{acct['username']}.")
    save(token, expires_in)


if __name__ == "__main__":
    main()
