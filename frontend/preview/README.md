# Browser preview

A read-only copy of MORE360 that runs as a plain web page. It uses the app's own pages and answers their requests from results recorded in the demonstration workspace (`public/data`). It has no database, saves nothing, and holds one filter at a time.

Build: `npx vite build -c preview/vite.config.mts`. The output is `preview/dist`.

`tools/record.py` and `tools/split.py` made the recorded data from a running API. Only ever record the demonstration workspace, after `seed --reset`, so the preview holds only Marketing, MOREtv and Youth.

`windows/` holds the start file and small PowerShell server used to give the built preview a local address on Windows. Put the build in `app/site` beside `app/serve.ps1`.
