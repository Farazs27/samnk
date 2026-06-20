#!/usr/bin/env python3
"""
extract_instagram.py
====================

Pulls public posts from an Instagram profile and turns them into the data
the website consumes:

    assets/feed.json          ← captions, links, local image paths, profile bio
    assets/feed/<id>.jpg      ← downloaded thumbnails

The website (js/main.js -> loadFeed) reads assets/feed.json automatically and
replaces the placeholder gallery tiles with the real photos. If the file is
absent, the site simply keeps its placeholders — so the page always renders.

--------------------------------------------------------------------------
USAGE
--------------------------------------------------------------------------
    pip install -r tools/requirements.txt

    # public profile, newest 9 posts
    python tools/extract_instagram.py dominikasoltani

    # log in (recommended — Instagram aggressively rate-limits anonymous
    # requests and may return HTTP 429). Use a throwaway / your own account.
    python tools/extract_instagram.py dominikasoltani --login YOUR_IG_USERNAME

    # how many posts, and where to write
    python tools/extract_instagram.py dominikasoltani --count 12 --out ../assets

--------------------------------------------------------------------------
NOTES / ETHICS
--------------------------------------------------------------------------
* Only works on PUBLIC profiles (or accounts the --login user follows).
* Respect Instagram's Terms of Service and the person's wishes. This is meant
  for building a profile owner's *own* website with their consent.
* Instagram changes its internals often; if extraction breaks, update
  instaloader (`pip install -U instaloader`).
"""

import argparse
import json
import os
import sys
import time
from getpass import getpass

try:
    import instaloader
except ImportError:
    sys.exit(
        "Missing dependency 'instaloader'.\n"
        "Install it with:  pip install -r tools/requirements.txt"
    )


def parse_args():
    p = argparse.ArgumentParser(
        description="Extract public Instagram posts into assets/feed.json for the website."
    )
    p.add_argument("username", help="Instagram handle to extract, e.g. dominikasoltani")
    p.add_argument("--count", type=int, default=9, help="Number of recent posts (default: 9)")
    p.add_argument(
        "--out",
        default=os.path.join(os.path.dirname(__file__), "..", "assets"),
        help="Output directory for feed.json + images (default: ../assets)",
    )
    p.add_argument("--login", metavar="IG_USER", help="Log in as this user (prompts for password)")
    p.add_argument(
        "--session-file",
        help="Path to a saved instaloader session (avoids re-entering password)",
    )
    p.add_argument(
        "--no-images",
        action="store_true",
        help="Only write metadata/links to feed.json; skip downloading image files",
    )
    return p.parse_args()


def build_loader(args):
    L = instaloader.Instaloader(
        download_pictures=False,      # we fetch thumbnails manually for control
        download_videos=False,
        download_video_thumbnails=False,
        download_comments=False,
        save_metadata=False,
        compress_json=False,
        quiet=True,
    )

    if args.session_file and os.path.exists(args.session_file):
        # Resume an existing session saved by a previous run / `instaloader -l user`
        user = args.login or os.path.basename(args.session_file).replace("session-", "")
        L.load_session_from_file(user, args.session_file)
        print(f"✓ Loaded session for '{user}' from {args.session_file}")
    elif args.login:
        pw = os.environ.get("IG_PASSWORD") or getpass(f"Instagram password for {args.login}: ")
        try:
            L.login(args.login, pw)
            print(f"✓ Logged in as '{args.login}'")
        except instaloader.exceptions.TwoFactorAuthRequiredException:
            code = input("Two-factor code: ").strip()
            L.two_factor_login(code)
            print(f"✓ Logged in as '{args.login}' (2FA)")
    return L


def download_image(L, url, dest_path):
    """Download a single image URL to dest_path using instaloader's session."""
    try:
        L.context.write_raw(L.context.get_raw(url), dest_path)
        return True
    except Exception as exc:  # noqa: BLE001 - keep going on individual failures
        print(f"  ! could not download image: {exc}")
        return False


def main():
    args = parse_args()
    out_dir = os.path.abspath(args.out)
    img_dir = os.path.join(out_dir, "feed")
    os.makedirs(img_dir, exist_ok=True)

    L = build_loader(args)

    print(f"→ Fetching profile @{args.username} …")
    try:
        profile = instaloader.Profile.from_username(L.context, args.username)
    except instaloader.exceptions.ProfileNotExistsException:
        sys.exit(f"✗ Profile '{args.username}' does not exist.")
    except instaloader.exceptions.LoginRequiredException:
        sys.exit(
            "✗ Instagram requires login to view this profile (private, or rate-limited).\n"
            "  Re-run with  --login YOUR_IG_USERNAME"
        )
    except instaloader.exceptions.ConnectionException as exc:
        sys.exit(f"✗ Connection/rate-limit error: {exc}\n  Try again later or use --login.")

    if profile.is_private and not profile.followed_by_viewer:
        sys.exit(
            f"✗ @{args.username} is private and the logged-in user does not follow them.\n"
            "  Ask Dominika to approve a follow, or log in as an account that does."
        )

    feed = {
        "username": profile.username,
        "full_name": profile.full_name,
        "bio": profile.biography,
        "profile_pic": None,
        "followers": profile.followers,
        "external_url": profile.external_url,
        "fetched_at": int(time.time()),
        "posts": [],
    }

    # Profile picture
    if not args.no_images:
        pic_path = os.path.join(img_dir, "profile.jpg")
        if download_image(L, profile.profile_pic_url, pic_path):
            feed["profile_pic"] = os.path.relpath(pic_path, out_dir).replace("\\", "/")
            feed["profile_pic"] = "assets/" + feed["profile_pic"]

    print(f"→ Collecting up to {args.count} posts …")
    count = 0
    for post in profile.get_posts():
        if count >= args.count:
            break

        short = post.shortcode
        entry = {
            "id": short,
            "url": f"https://www.instagram.com/p/{short}/",
            "caption": (post.caption or "").strip(),
            "likes": post.likes,
            "is_video": post.is_video,
            "timestamp": int(post.date_utc.timestamp()),
            "image": None,
        }

        if not args.no_images:
            img_path = os.path.join(img_dir, f"{short}.jpg")
            thumb = post.url  # high-res display image (thumbnail for videos)
            if download_image(L, thumb, img_path):
                entry["image"] = "assets/feed/" + f"{short}.jpg"
            # Be gentle to avoid rate limits
            time.sleep(1.2)

        feed["posts"].append(entry)
        count += 1
        print(f"  • {count:>2}. {short}  {entry['caption'][:48]!r}")

    out_json = os.path.join(out_dir, "feed.json")
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(feed, fh, ensure_ascii=False, indent=2)

    print("\n✓ Done.")
    print(f"  {len(feed['posts'])} posts → {out_json}")
    print(f"  images → {img_dir}")
    print("\nOpen index.html (or run a local server) and the gallery will use the real photos.")


if __name__ == "__main__":
    main()
