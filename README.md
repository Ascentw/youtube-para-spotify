# YouTube → Spotify

**Smuggling playlists across the border.**

Creates a playlist on your Spotify from:

- a **YouTube** or **YouTube Music** playlist, public or unlisted
- a **text file**, with one song per line

It looks up each song, shows what it found and only creates the playlist after you say yes. Anything without a reliable match goes to `nao-encontradas.txt` (not found) instead of the wrong song slipping in.

> The program talks in Portuguese. When it asks `[s/N]`, type `s` for yes.

## Before the first run

You need Python 3.11 or newer and a **Premium** Spotify account, which Spotify requires for using its API.

1. Go to [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard), accept the terms if they show up, and click **Create app**.
2. Give it a name and a description. Under **Redirect URI**, enter `http://127.0.0.1:8888/callback`, click **Add** and save.
3. Copy the **Client ID**. The *client secret* is not used, so do not paste it anywhere.
4. Download this project and install what it uses:

```
pip install -r requirements.txt
```

## Usage

```
python playlist.py "https://music.youtube.com/playlist?list=..." --nome "My playlist"
python playlist.py musicas-exemplo.txt --nome "Test"
```

The first time, it asks for the Client ID and opens the browser so you can sign in. After that, it remembers both.

| Option | What it does |
|---|---|
| `--nome "..."` | name of the new playlist |
| `--publica` | shows the playlist on your profile. Without it, the playlist stays off your profile |
| `--sim` | creates it without asking first |

## Good to know

- Fan videos with messy titles are what gets left out most. YouTube Music playlists usually match better.
- Remixes, live and acoustic versions are not swapped for the original. If Spotify does not have that version, it goes to the not-found list.
- The playlist starts off your profile, but anyone with the link can open it. Spotify does not let a program create a truly private playlist. To lock it, open the playlist, click the three dots and choose **Make private**.
- Your sign-in is stored in `.cache` and the Client ID in `client_id.txt`, only on your computer. Git ignores both.
- It is a one-way trip: from YouTube to Spotify.
- A very large playlist may hit Spotify's limit. The program tells you and stops, saying what was already done.

Tests, with no internet and no account: `python -m unittest testes`

[MIT](LICENSE) license. Independent project, not affiliated with Spotify or YouTube.
