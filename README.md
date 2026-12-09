# Air Heater IIoT – final website

A static HTML/CSS/JS site with no build step and no external dependencies. Open `index.html` locally, or publish the folder on a web server.

## Structure

| File / folder | Contents |
|---|---|
| `index.html` | Summary, simplified system sketch, key results, contents |
| `introduction.html` | Background, problem description, requirements |
| `methods.html` | Detailed architecture, model, tuning, control application, Modbus, database application, ER diagram, web application, Azure |
| `results.html` | Bode diagram, step response, HMI, dashboard, verification |
| `demo.html` | Interactive simulation in the browser plus video |
| `code.html` | Editor-style source viewer (reads `js/sources.js`) |
| `discussions.html`, `conclusions.html`, `references.html` | Discussions, conclusions, references |
| `src/` | The source code from Lab 3 (no secrets; the user name in `airheater.service` is replaced by `<service-user>`) |
| `js/sources.js` | Generated from `src/`. Regenerate it if you change the files in `src/` |

## Before publishing

1. **Video:** copy a compressed version of `LAB 3/Lab3_presentasjon/Lab3_AirHeater.mp4` to `media/airheater_demo.mp4`.
   The original is about 197 MB, which is over GitHub's 100 MB file limit. Compress it (for example with HandBrake or `ffmpeg -i Lab3_AirHeater.mp4 -vcodec libx264 -crf 28 -preset slow -acodec aac -b:a 96k airheater_demo.mp4`), or upload it to YouTube and replace the `<video>` element in `demo.html` with an `<iframe>`.
2. **Do not publish** `Beksrivelse.pdf` or `README.md` (the course description has nothing to do with the website).
3. Validate the HTML at <https://validator.w3.org>.

## Publish with GitHub Pages

1. Create a public repository, for example `airheater-iiot`.
2. Upload everything except `Beksrivelse.pdf` (drag and drop in "Add file > Upload files", or use `git push`).
3. Go to Settings > Pages > Source: "Deploy from a branch", branch `main`, folder `/ (root)`.
4. The site will be at `https://<username>.github.io/airheater-iiot/` after a minute or two.

## Alternative: USN web01

Upload the contents to `public_html` with WinSCP/FileZilla (2FA required). URL: `https://web01.usn.no/~<student number>`.
