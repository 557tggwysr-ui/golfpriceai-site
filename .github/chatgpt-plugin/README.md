# GolfPrice AI in ChatGPT's plugin directory

Anyone using ChatGPT can find and add a plugin in the directory, instead of turning on developer mode and pasting an
address. This folder is the package OpenAI asks for. OpenAI's guide: https://developers.openai.com/plugins/deploy/submission

One-off, about 30 minutes (John's accounts, so John submits):

1. **Update the connector.** Cloudflare > Workers > golfpriceai-mcp > Edit code: paste `workers/mcp-worker.js`, Deploy.
2. **Verify who you are.** platform.openai.com > organisation settings > verify as an individual or business. That name is shown on the listing.
3. **Upload the ZIP** at platform.openai.com/plugins. Zip the *contents* of this folder (plugin.json, mcp.json, assets), not the folder and not this file.
   Pick the category from OpenAI's own list if "Shopping" isn't on it.
4. **Prove the address is ours.** OpenAI shows a code. Cloudflare > golfpriceai-mcp > Settings > Variables: add `OPENAI_APPS_CHALLENGE` with that code, then press Verify.
5. **Record a one-minute screen video** of the five test questions in ChatGPT and paste its link (an unlisted YouTube video works).
6. **Submit.** After approval, press Publish.

The five test questions and three "should not work" questions are already in plugin.json. No test account is needed: there is no sign-in.
Bump `version` and `release_notes` for any later change to the tools, and resubmit.
