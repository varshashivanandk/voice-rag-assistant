# Voice Test Checklist

Test in Chrome or Edge. Mark each ✔ / ✘ with a note.

| # | Test | Expected | Result |
|---|------|----------|--------|
| 1 | Press 🎤, say "How many days of sick leave do I get?" | Live words appear in the box; after a pause the transcript stays in the box (not sent) | |
| 2 | Edit the transcript, press Ask | The edited question is sent | |
| 3 | Press 🎤 then ■ Stop mid-sentence | Words heard so far are kept | |
| 4 | Press 🎤 then Cancel | Nothing is kept | |
| 5 | Mumble / speak unclearly | "not sure I heard that right" warning + 🎤 Try again | |
| 6 | Press 🎤 and say nothing | "No speech was detected" + Retry | |
| 7 | Block the microphone in the address bar, press 🎤 | "Microphone permission was denied" message | |
| 8 | Open in Firefox | "Voice input needs Chrome or Edge"; typing still works | |
| 9 | Ask a question with "Read answers aloud" on | Answer text shows and is read at the same time; [1] markers not read | |
| 10 | Pause / Resume / Stop while reading | Reading pauses, resumes, stops | |
| 11 | 🔊 Read aloud on an older answer | That answer is read | |
| 12 | Voice settings: change language to English (US), pick a voice, speed 1.3× | Recognition and reading use the new settings | |
| 13 | Tick "Send spoken questions automatically" | Clear speech is sent without pressing Ask | |
| 14 | Spoken follow-up: "what about casual leave?" | Shown as "Understood as: …" and answered | |
| 15 | Play a long answer (more than 5 sentences) | The whole answer is read without stopping early | |
| 16 | Pause, then press Resume after a few seconds | Reading continues from the same place | |
| 17 | Disconnect the network, press the microphone | "needs an internet connection" message, typing still works | |
| 18 | Open Voice settings | Shows whether voice input and reading aloud are available | |
| 19 | Open the deployed site over http (not https) | "needs a secure (https) connection" message | |
| 20 | After the tests, open Analytics, Voice reliability | Counts match the attempts made (clean, no speech, errors) | |

## Browser compatibility

| Browser | Voice input | Read aloud | Notes |
|---|---|---|---|
| Chrome (desktop, Android) | | | |
| Edge (desktop) | | | |
| Safari (macOS, iOS) | | | |
| Firefox | | | Voice input is expected to be unavailable; typing and reading aloud should work |
