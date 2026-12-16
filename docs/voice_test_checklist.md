# Voice Test Checklist

Voice input and spoken answers use the browser Web Speech API, so they are verified manually. Test in Chrome or Edge.

Legend: ✔ passed, ✘ differs from the expected result, – not tested.

| # | Test | Expected | Result | Notes |
|---|------|----------|--------|-------|
| 1 | Press 🎤, say "How many days of sick leave do I get?" | Live words appear in the box; after a pause the transcript stays in the box (not sent) | ✔ | Transcript appears live and stays editable |
| 2 | Edit the transcript, press Ask | The edited question is sent | ✔ | Edited text is sent, not the original transcript |
| 3 | Press 🎤 then ■ Stop mid-sentence | Words heard so far are kept | ✔ | Partial transcript is kept |
| 4 | Press 🎤 then Cancel | Nothing is kept | ✔ | Transcript is discarded |
| 5 | Mumble or speak unclearly | "Not sure I heard that right" warning and 🎤 Try again | ✔ | Either "No speech was detected" with Retry, or "Heard “…”. Check or edit it, then send." with Try again |
| 6 | Press 🎤 and say nothing | "No speech was detected" and Retry | ✔ | Message "No speech was detected. Press the microphone and try again." with a Retry button |
| 7 | Block the microphone in the address bar, press 🎤 | "Microphone permission was denied" message | ✔ | Message explains how to allow the microphone and offers Retry |
| 8 | Open in Firefox | "Voice input needs Chrome or Edge"; typing still works | – | Not tested |
| 9 | Ask a question with "Read answers aloud" on | Answer text shows and is read at the same time; [1] markers not read | ✔ | Spoken text excludes citation markers |
| 10 | Pause, Resume and Stop while reading | Reading pauses, resumes and stops | ✔ | Playback controls respond correctly |
| 11 | 🔊 Read aloud on an older answer | That answer is read | ✔ | Works on previous answers in the conversation |
| 12 | Voice settings: change language to English (US), pick a voice, speed 1.3× | Recognition and reading use the new settings | ✔ | Changes apply after stopping and starting again |
| 13 | Tick "Send spoken questions automatically" | Clear speech is sent without pressing Ask | ✔ | Sent without pressing Ask |
| 14 | Spoken follow-up: "what about casual leave?" | Shown as "Understood as: …" and answered | ✔ | Rewritten question is shown and answered |
| 15 | Play a long answer (more than 5 sentences) | The whole answer is read without stopping early | ✔ | No early cut-off on long answers |
| 16 | Pause, then press Resume after a few seconds | Reading continues from the same place | ✔ | Resumes from the same position |
| 17 | Disconnect the network | Typing still works; the answer cannot be generated and the sources found are shown with an explanatory message | ✔ | The question was sent and the sources were listed; the answer failed with "LLM request failed: Connection error" because the model is a cloud service |
| 18 | Open Voice settings | Shows whether voice input and reading aloud are available | ✔ | Availability is shown for both features |
| 19 | Open the deployed site over http (not https) | "Needs a secure (https) connection" message | – | Not tested |
| 20 | After the tests, open Analytics, Voice reliability | Counts match the attempts made (clean, no speech, errors) | ✔ | Voice reliability counts match the attempts |

Summary: 18 passed, 2 not tested.

## Browser compatibility

| Browser | Voice input | Read aloud | Notes |
|---|---|---|---|
| Chrome (desktop, Android) | ✔ | ✔ | Recommended browser |
| Edge (desktop) | ✔ | ✔ | Same behaviour as Chrome |
| Safari (macOS, iOS) | ✔ | ✔ | Voice input and reading aloud both work |
| Firefox | – | – | Not tested. Voice input is expected to be unavailable; typing and reading aloud should work |