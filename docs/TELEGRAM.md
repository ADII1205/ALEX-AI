# Telegram gateway: setup and privacy

This optional inactive template accepts private Telegram text messages and, only after explicit opt-in, short voice notes. It routes to existing local ALEX webhooks using an explicit command, never model-selected routing. It replies with text, not synthesized audio.

1. Import [alex-telegram.json](../workflows/alex-telegram.json). Import, configure, and activate the public, workspace and personal agents you want to use.
2. Create a Telegram bot using BotFather; store its token in an n8n Telegram credential, not in source files. Select the credential in Telegram Trigger, Download Voice and Telegram Reply.
3. Set **both** Restrict to Chat IDs and Restrict to User IDs in the trigger to your own numeric Telegram user ID. Replace the default `OWNER_ID = '0'` in Owner Allowlist with the same ID. The gateway rejects all requests by default until configured, and rejects group chats.
4. Telegram needs a publicly reachable HTTPS webhook. Configure n8n's external webhook URL and a restricted reverse proxy; expose only the necessary Telegram callback path, not the editor or ALEX agent webhooks. See [Telegram Trigger documentation](https://docs.n8n.io/integrations/builtin/trigger-nodes/n8n-nodes-base.telegramtrigger/). Do not run competing triggers on the same bot.
5. In Call ALEX Agent, select a Header Auth credential with `X-ALEX-Key` and the secret used by the target agents. The default URLs are fixed to the same n8n instance at `http://127.0.0.1:5678/webhook/`; adjust only to your trusted internal instance if required. Agent workflows should not be publicly exposed.
6. Text commands: `/public find papers on drug delivery`, `/workspace list upcoming events`, `/personal show tasks`. The route is mandatory and unrecognized routes return usage instructions. Never include private information in public searches.
7. Optional voice: configure OpenAI credentials in Speech to Text and change `ENABLE_CLOUD_VOICE` to true only if you consent to sending the recording to the transcription provider. Voice notes must be at most 120 seconds and 5 MiB; say “workspace, show upcoming events” or another route name followed by a request. The exact supported recording formats depend on your provider and node version. Telegram itself also processes all messages and replies, so do not use this channel for sensitive data. Costs may apply. For strictly local voice, replace transcription with your own local service.
8. Test the text route first with harmless queries, then test optional voice. The bot returns text up to 3,500 characters; text-to-speech is not implemented. No write tools are added by this gateway. Keep access restricted and verify data handling before using private accounts.

## Verification

The gateway JSON was checked for valid node connections, default-deny owner controls, text/voice conditions, and fixed agent routing using local JavaScript assertions. Live n8n import, Telegram registration, actual audio decoding, and end-to-end execution have not been verified. The template is a developer preview and requires testing on your own instance. No bot token, API key, or real user ID is committed.
