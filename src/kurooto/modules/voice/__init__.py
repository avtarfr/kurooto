"""Voice: talk and listen (0.8.8). Kurooto speaks through this computer's speakers with a voice made here (Kokoro,
or Piper), and, when you turn listening on, hears the room through the microphone, all on this computer.

What it hears goes through the gate (gate.py): voice activity, its name (names.py: as Whisper may spell it; your own
openWakeWord model too, if you give one), the words written out here
(faster-whisper) and, when the rules can't tell, the model on this computer. Noise and people talking to each other
are dropped on the spot: their words are never stored, logged or sent. Only speech the gate decides is said to
Kurooto opens the portal (portal.py), and only those turns go to the AI you picked, like a chat message; the answer
comes back as text on the dashboard and aloud. The portal closes at once when what follows isn't to Kurooto, or after
voice.listen.close_s seconds of nothing said to it.

Listening stops while you're on a call, while Kurooto is paused, at night if you turn voice.listen.night off, on
battery in saver mode, and when muted (/voice mute, `kurooto voice mute`, POST /api/voice/mute). Sound never
touches the disk.

The dashboard: GET /api/voice (state, engines, switches), POST /api/voice/say {text}, POST /api/voice/mute {on},
POST /api/voice/shape {text} (shape.py), and the live stream's {"t": "voice"} messages: voice_state, voice_level,
voice_text, voice_speak, voice_heard (docs/wiki/dev/voice.md).

Voice ID (0.8.10, voiceid.py; voice.speaker_id.on, off by default): only the owner's voice can make Kurooto act; any
other voice, or one it isn't sure of, can only chat (core/guest.py). Its own page is /voice-id; /voice id and /voice
enrol are typed only, never by voice.

Hooks for add-ons (0.8.12): listen_once(timeout_s) takes the next stretch of speech, any voice, through this listener,
written out here and handed to the add-on only (never the gate, the portal or the AI); guest_reply(text, name) is one
chat turn through the guest path (core/guest.py: no tools, none of the owner's data). Switches voice.addons.listen and
voice.addons.chat. (0.9.0) An add-on that recognises the guest in front of it may name them (a feature's
guest_name(), core/guest.py addon_name): the first answer of the conversation starts "Hi <name>." (a set phrase made
here, never by the AI), and the name reaches the guest's AI only when guests are answered on this computer. Switch
voice.addons.guest_name.

Listening better (0.8.13): careful calls when someone else may be talking (voice.listen.careful_name, chatter_s), the
conversation going on without its name (voice.listen.follow_s), being told off (voice.listen.told_off: it stops,
closes the conversation, notes a misfire), and the gate learning at night from how its turns went
(voice.listen.learn_nightly, learn.py). Voice ID gets Face presence's help (voice.speaker_id.face_assist) and keeps a
"not sure" voice the owner's in a conversation he opened (voice.speaker_id.carry_talk).

Barge-in (voice.listen.barge_in, barge.py): while Kurooto speaks, the microphone isn't dropped any more; your voice
(Voice ID) or a stretch clearly louder than its own echo stops it at once, and what you said is then a told-off stop, a
new turn in the same conversation, or it just listens.

Only someone in front of it (voice.listen.need_face, on by default; it does something only while Face presence is on
and enrolled): a turn may be addressed, by any rule but the wake word, only when Face presence saw a face close to the
camera (voice.listen.face_near of the owner's usual desk face height) and facing it (voice.listen.face_yaw_deg) during
the stretch or within FACE_AFTER_S of its end (core/nearby.py keeps the times and counts only). Else it's chatter ("no
one facing it nearby"): a roommate on a phone call across the room isn't answered. While Voice listens it holds the
camera (Face.hold_watch, core=True), never past Face presence's own pauses; when the camera can't see,
voice.listen.need_face_fallback says what happens: "voice" (the voice rules alone) or "none" (nothing answered by voice
until it can). Told-off phrases are always heard; typed /voice commands never go through here.

Speed (0.8.16, fast.py): each turn is timed (voice.listen.timing: a voice_timing event, medians in /voice); a soft
sound says it heard you while the AI thinks (voice.speak.ack); the answer is spoken a sentence at a time as the AI
writes it, when it can stream (voice.speak.stream); plain chat may go to a quicker AI (voice.listen.fast_brain); the
engines are warmed when listening starts (voice.listen.warm_up, voice.listen.warm_brain).

Look at it to talk (0.8.17, voice.listen.look_to_talk, on by default; like need_face it does something only while Face
presence is on and enrolled): the owner's face, close and turned to the camera within look_yaw_deg and look_pitch_deg
(tighter than face_yaw_deg), for look_dwell_s, opens the conversation as its name alone would, silently
(Portal.look, gate rule 5b): what he says next counts without the name. YuNet gives the head's direction, not the
eyes', so without more this is "your head turned to it"; with look_gaze on, the eye model here and his eyes calibrated
on the Face page (0.8.17, modules/face/gaze.py), it's his eyes on the camera (the head's turn and the irises together,
within look_gaze_yaw_deg and look_gaze_pitch_deg), and the status's look_to_talk.by says which. It stays open while
he keeps looking; looking away for look_away_s before anything was said closes it (a conversation going on is left to
close_s and follow_s). One look opens it once: after it closes, he looks away and back. Never while Voice is off,
muted, blocked (a call, the night, paused), on any call, or while Kurooto is asleep; the stretch still goes through
Voice ID (someone else's voice isn't written out, as when the conversation is closed) and the chatter rules. Only
two times are kept, in memory (core/nearby.py).

0.9.2: room modes (room.py, voice.room_modes.on): alone, company, night and silent, each a table that only tightens
these settings (read through setting()), ending by itself; /room, POST /api/voice/room, the phone app, a phrase in his
own voice, and room_mode()/set_room_mode() for add-ons. Every sound goes through one output stage (outstage.py:
levelling, night's gain, a -3 dBFS limiter). voice.degrade (ears.py): the named microphone lost -> this computer's
default one within about two seconds, and back; Kokoro failing -> Piper, when it's already set up; else captions."""

from __future__ import annotations

import asyncio
import queue
import re
import threading
import time
import urllib.parse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING

from kurooto.core import here, nearby
from kurooto.core.config import register_defaults
from kurooto.core.state import jload, jsave
from kurooto.modules.base import Command, Incoming, Module
from kurooto.modules.voice import fast, outstage, trace
from kurooto.modules.voice import shape as shape_mod
from kurooto.modules.voice.barge import Barge, cut_in
from kurooto.modules.voice.captions import Captions
from kurooto.modules.voice.gate import (
    ADDRESSED,
    CHATTER,
    EXACT,
    KNOWN,
    LOOKED,
    NOISE,
    TAPPED,
    TOLD_OFF,
    Context,
    Decision,
    Gate,
    Heard,
    told_off,
)
from kurooto.modules.voice.learn import NIGHT_AT, Learner
from kurooto.modules.voice.live import Live
from kurooto.modules.voice.parts import KOKORO_VOICES, STT_MODELS, Parts
from kurooto.modules.voice.portal import Portal
from kurooto.modules.voice.room import Room
from kurooto.modules.voice.voiceid import CLAIM_WHY, NO_VOICE, VoiceID

if TYPE_CHECKING:
    from collections.abc import Callable

    from kurooto.app import App

    Output = Callable[[bytes, int, threading.Event], bool]

register_defaults(
    "voice",
    {
        "speak": {
            "on": True,  # Kurooto speaks through this computer's speakers (while Voice is on)
            "engine": "kokoro",  # the voice made on this computer: kokoro (natural, ~0.55 GB), piper (lighter) or off
            "voice": "",  # Kokoro's voice (af_heart, af_bella, am_michael, bf_emma, bm_george ...); empty: af_heart
            "rate": 1.0,  # speaking speed: 1.0 normal, 0.8 slower, 1.2 faster
            "what": "voice",  # what's read aloud: voice (answers to what you said aloud), all (every AI answer) or off
            "max_chars": 800,  # a longer answer is read this far, then "the rest is on screen"
            "numbers_as_words": True,  # say times, dates, money, versions and units as a person would (only aloud)
            "join_sentences": True,  # short sentences spoken together (up to ~200 characters), not each on its own
            "ack": "tone",  # while the AI thinks, a soft sound says it heard you: tone, word ("Hmm.") or off
            # (0.16.9) with a Gemini key: what's said here (greetings, "Yes?", reminders, answers from the usual AI) in
            # Gemini Live's voice too (calls.voice), so it has one voice; those words go to Google (reader.py)
            "live_voice": False,
            "stream": True,  # speak the answer a sentence at a time as the AI writes it (when the AI can stream)
            # (0.9.0) with Face presence's "stepped away" (face.away.on): stop reading an answer when it sees you've
            # left; the rest is on screen and offered when you're back (face.greet.say "answers")
            "stop_when_gone": False,
            # 0.9.0: with someone else at the desk, an answer isn't read aloud by itself (speak.what "all"): it stays
            # on screen, and a message offers "Read it aloud"
            "guests_private": False,
            # (0.9.1) a due reminder or a question for you (not an approval) is also said aloud while Face presence has
            # you alone at the desk; the phone copy still comes, and your own spoken answer (Voice ID: your voice)
            # closes it everywhere. Each through Calm's rules (voice.messages.reminder / .question)
            "messages": False,
        },
        # 0.9.0: after the greeting's "Want to go through them?", a yes said aloud goes through the waiting questions
        # one by one and takes your spoken answers (your voice only; approvals stay a tap)
        "answers_questions": True,
        "listen": {  # hearing: what it listens for, when, and what counts as said to it
            "on": False,  # listen through the microphone, all on this computer; only turns said to Kurooto leave
            "wake_word": "",  # a wake word model of your own (an openWakeWord .onnx path); empty: its name wakes it
            "wake_threshold": 0.5,  # how sure the wake word model must be (0 to 1)
            "name_variants": [],  # more spellings of its name to accept (Whisper's mishearings of Kurooto are built in)
            "model_judge": True,  # when the rules can't tell, the model on this computer judges (off: rules only)
            "threshold": 0.7,  # the local model's confidence below which speech counts as not said to Kurooto
            "close_s": 8,  # seconds with nothing said to it before the conversation closes
            "after_speak_s": 6,  # a question or request this many seconds after it spoke counts as an answer to it
            "night": True,  # listen during the night hours too (off: it stops for availability.night)
            "calls": False,  # keep listening during a phone call (off: it stops while you're on one)
            # 0.9.0: also stand down while the phone app says it's in another call (WhatsApp, Meet); off: it listens
            "phone_call": False,
            "stt_model": "base",  # the transcriber's size: tiny (75 MB), base (145 MB) or small (484 MB, better)
            "language": "",  # the language you speak, e.g. en or hi; empty: worked out each time
            "device": "",  # the microphone: empty is the system's default; a name or number from sounddevice
            "early": True,  # write the words out at your first short pause; a finished question ends the turn sooner
            "auto_gain": True,  # hearing follows the room: speech must stand above its noise; quiet voices evened up
            "auto_gain_snr_db": 6,  # with auto_gain: how far above the room's noise speech must be (dB; higher: strict)
            "levels": True,  # send the microphone's loudness to the dashboard for its waveform (numbers only)
            "conversation_mode": True,  # with Voice ID: while another voice is here, only its name opens a talk
            "conversation_s": 60,  # conversation mode lasts this many seconds after the last other voice
            "conversation_follow_s": 4,  # in conversation mode, a reply to what it said counts only this soon after
            "careful_name": True,  # someone else may be talking: its name counts only said first, as a call
            "chatter_s": 60,  # speech not to it this recent (any voice) makes it careful with its name
            "follow_s": 20,  # after it answers, what the same voice says this soon counts, statements too (0: off)
            "told_off": True,  # "stop", "not you", "never mind" right after it opened or spoke: it stops and closes
            "learn_nightly": True,  # learn at night from turns that went well or were told off (numbers only)
            "barge_in": True,  # talk over Kurooto to stop it: your voice (Voice ID) or louder than its own echo
            # (0.9.4) a cut-in known to be your voice (the voice check, or Voice ID's verdict on it) never resumes:
            # it stops, and words it can't make out leave the conversation open for your next ones (off: it carries
            # on after anything that isn't "stop", a question or a request, as before)
            "barge_owner_stops": True,
            # (0.9.3) echo cancelling: its own voice taken out of the microphone's sound (before barge-in, the VAD and
            # Voice ID hear it), with what it plays as the reference; needs the speexdsp library on this computer.
            # auto: on while it plays on an add-on's output (a phone that also hears); on: this computer's speakers
            # too; off
            "aec": "auto",
            "need_face": True,  # with Face presence on: answer only someone close to the camera and facing it
            "face_near": 0.5,  # close: a face at least this share of your usual desk face height (0.5: twice as far)
            "face_yaw_deg": 35,  # facing: turned at most this many degrees away from the camera
            # (0.16.8) your voice, when Voice ID is sure of it and nobody else is about, needs no face to call it by its
            # name, to go on with a talk or to cut in: turn away, lean back, walk about
            "own_voice": False,
            "need_face_fallback": "voice",  # the camera can't see (paused, covered, busy): voice (its rules) or none
            "look_to_talk": True,  # with Face presence on: looking at the camera opens the conversation, no name needed
            "look_dwell_s": 1.0,  # looking at it this long opens it (a glance doesn't)
            "look_yaw_deg": 15,  # looking at it: head turned at most this many degrees left or right of the camera
            "look_pitch_deg": 15,  # and nodded at most this many degrees up or down from your enrolment's front face
            "look_away_s": 3.0,  # looking away this long, with nothing said to it yet, closes it again
            "look_gaze": True,  # with your eyes calibrated on the Face page: your eyes on the camera, not your head
            "look_gaze_yaw_deg": 10,  # by the eyes: gaze at most this many degrees left or right of the camera's lens
            "look_gaze_pitch_deg": 10,  # and at most this many degrees above or below it
            "look_gaze_dwell_s": 0.0,  # by the eyes: looking this long opens it (0: the first frame with them on it)
            # (0.8.18) anyone's look opens it, not only yours (a guest is still a guest: chat only); off: yours only
            "look_anyone": True,
            # (0.8.18) with others here (careful calls, conversation mode), a look plus its name heard any way counts
            # as the call, so a misheard name isn't dropped; off: a look counts there only before a question or request
            "look_in_company": True,
            # (0.9.0) with Brain's phone places sensor: stop listening while your phone is out (left a saved place)
            "phone_away": False,
            # (0.9.0) two people close and facing the camera while Voice ID hears a voice not yours: two voices, so
            # what's said is people talking to each other (gate rule 6), and that guest's look doesn't open a talk
            "count_voices": False,
            # (0.9.0) a tap on a device an add-on watches (the Body face) opens the conversation as its name would
            # (Voice.tapped); the add-on has its own switch too
            "tap_to_talk": True,
            # (0.9.0) when a talk at the desk ends, its text lines (yours and its answers, never sound, never anyone
            # else's) go where a phone call's do: the call transcripts and their gists, open threads ("I'll send it
            # tonight"), and a line in the day's note under "Desk talks"
            "after_talk": True,
            "timing": True,  # time each turn from your last word to its first sound (numbers only; medians in /voice)
            "fast_brain": "same",  # plain chat by voice: same (your AI), local (this computer's model) or fastest
            "warm_up": True,  # when listening starts, warm the transcriber and the voice so the first turn is quick
            "warm_brain": True,  # and the AI's program (Claude Code's files; with fast_brain local, the local model)
            "live": False,  # your own turns answered by Gemini Live, speech to speech: their sound goes to Google
            # (0.9.0) a turn Live answered is noticed like a typed message (App.after_turn): Brain's tone and reply
            # tracking, what it sets up ("I have a quiz every Thursday") and the threads it opens or closes
            "live_after": True,
            # (0.9.2, with live) every turn said to it goes to Gemini Live, face seen or not: yours (Voice ID) to your
            # session, anyone else's and your unsure ones to a separate guest session with no tools and none of your
            # data. Their sound goes to Google too
            "live_everyone": False,
            # (0.9.2) one numbers-only row per stretch heard (gate, face, Voice ID's word and score, the way it went,
            # each stage's ms), the last 20 in memory: /voice turns, the dashboard, add-ons on this computer
            "trace": True,
            # (0.9.2) a turn whose words took longer than this (s) to write out and judge isn't answered half a minute
            # late: it says "Sorry, I lost you there. Say that again?" and listens on; never another AI (0: off)
            "stage_deadline_s": 0,
            # (0.9.2, with early) when your words stop on an unfinished note ("and", "so", a trailing comma), it waits
            # up to 1.4 s of quiet for the rest before taking the turn, instead of 0.7 s
            "wait_unfinished": False,
            # (0.9.2, with live) Gemini Live's connection is opened ahead (no sound sent) when Face presence recognises
            # you looking at it, or your wake word in your voice, so your turn doesn't wait for it; closed after 30 s
            # unused. Your session's setup (its instructions) goes to Google then, before you speak
            "live_prewarm": False,
            # (0.9.2, with live) the fast way to Live: your face looking at the camera and talking opens Live's
            # connection while you speak, and the gate judges at your first pause, so the turn goes the moment it ends.
            # Only turns the gate judged addressed are ever sent
            "fast_live": False,
            # (0.15.0, with live, live_prewarm and Voice ID; sooner.py) your turn goes to Live while you're still saying
            # it, once Voice ID knows your voice and it looks meant for Kurooto (a conversation open, or your face
            # looking at it and talking). The answer is played only if the gate then says it was
            "live_early": False,
        },
        "captions": {  # (0.16.1) what it says aloud, on screen word by word as it's said (captions.py); nothing is sent
            "on": True,  # on the dashboard and in the terminal
            "desktop": False,  # and as one notification on this computer's desktop that changes as it speaks
        },
        "live": {  # (0.9.2) Gemini Live at the desk (voice.listen.live)
            # two failed connections in 10 minutes: "Live resting", turns go the usual way at once (no 5 s wait), and
            # it tries again in the background every minute with an empty setup
            "breaker": {"on": False},
            "ack": False,  # a soft sound when Live hasn't answered 0.6 s after you stopped, and when it runs a tool
            # Live keeps your conversation's context for 10 minutes across closings (your own session only, never a
            # guest's): Google's resumption handle, kept in memory
            "resume": False,
            "spoken_max_s": 0,  # Live stops speaking at the first sentence end past this many seconds (0: off)
        },
        "speaker_id": {
            "on": False,  # Voice ID: only your voice can make Kurooto act; others can only chat (enrol first)
            "mode": "owner_only_acts",  # owner_only_acts (others may chat) or owner_only_at_all (others: one line)
            "model": "campplus-en",  # campplus-en (English, most accurate) or campplus-multi; a change: enrol again
            "strictness": "normal",  # relaxed, normal or strict (turns you away more often; strangers almost never)
            "threshold": 0.0,  # 0: worked out from your own samples; a number overrides it (held to 0.30 to 0.95)
            "margin": 0.05,  # the "not sure" band just below the threshold; not sure counts as not you
            # shorter than this is never "someone else", only not sure when it isn't clearly you; strict: never you
            "min_speech_s": 1.0,
            "carry": True,  # a short reply right after a turn it knew was you counts as you (not if clearly not)
            "carry_s": 15,  # how long after your last recognised turn a short reply may carry it
            "gate": True,  # check the voice before writing words out: others not calling it are never transcribed
            "tell_guests": True,  # once per conversation, tell others they can chat but only you can make it act
            "guest_brain": "main",  # who answers others: main (your AI, none of your data) or local (this computer)
            "guest_per_hour": 20,  # at most this many answers to others an hour
            "adapt": False,  # improve over time: turns it was very sure were you refine your voice print (undo)
            "adapt_max": 40,  # at most this many learned turns are kept (oldest replaced)
            "adapt_per_day": 10,  # at most this many learned turns a day
            "spoken_enrol": True,  # during enrolment Kurooto says each step aloud (off: the page shows it only)
            "face_assist": True,  # a "not sure" voice counts as you while Face presence sees only your face
            "carry_talk": True,  # a "not sure" voice stays you in a conversation you opened (with carry)
            # (0.9.2) through a microphone it wasn't enrolled on, turns proven yours (only your face in view, one voice,
            # 2 s of speech; or "that was me") build that microphone's own print, used after your one-time yes;
            # vectors only, sealed with your voice print
            "per_device": True,
            "per_device_per_day": 10,  # at most this many such turns a day per microphone
            # (0.9.2) a tap on an add-on's device (the Body face) within claim_s of a "not sure" turn, with only your
            # face in view: it was you, and the turn is heard again as yours (its sound held in memory that long only)
            "claim": True,
            "claim_s": 10,  # how long after a "not sure" turn a tap can claim it
            "claim_per_day": 5,  # at most this many claims a day
        },
        "degrade": {
            # (0.9.2) the microphone named in voice.listen.device goes away (an add-on's phone unplugged): listening
            # carries on from this computer's default microphone within about two seconds, and goes back when it's back
            "ears": False,
            # (0.9.2) Kokoro fails to load or to speak: Piper speaks instead, only when it's already set up (nothing is
            # fetched); without it, the answers are on screen only
            "piper": True,
        },
        "audio": {
            "backend": "auto",  # how sound is played and recorded: auto, pipewire (pw-play/pw-record) or portaudio
        },
        # (0.9.0) what Kurooto says aloud by itself (a greeting, an add-on's line) also shows in the app's and the
        # dashboard's Chat, and the next thing you type there is told it said it (answers to you are there already)
        "mirror_to_chat": True,
        "addons": {
            "listen": True,  # an add-on may take one stretch of speech at a time (written out here, never sent)
            "chat": True,  # an add-on may have Kurooto chat with someone through the guest path (no tools, no data)
            # (0.9.0) an add-on that recognises a guest may name them: the first answer starts "Hi <name>." (a set
            # phrase, never the AI's), and the name goes to the guest's AI only when that's this computer's model
            "guest_name": True,
        },
    },
)

LOOPBACK = ("127.0.0.1", "localhost", "::1")
MIC_CHECK_S = 30
JOB_WAIT_S = 600
RETRY_S = 60  # a microphone that failed is tried again after this long
ONCE_MAX_S = 60.0  # listen_once waits at most this long for speech to start
ONCE_WORK_S = 30.0  # and this long more for a stretch it took to be written out
SAID_S = 4.0  # (0.16.3) this much of what it said last is kept while it speaks, to say a cut piece again whole
HOLD_MAX_S = 12.0  # (barge-in) held this long without release() or stop(): it stops
# voice.listen.need_face: who's in front of it
FLAPS, FLAP_REST_S = 4, 600.0  # (0.15.0, mute) muted this often in a minute by an add-on: ignored for this long
FACE_HOLD = "voice: who's talking"  # the camera hold's reason, shown on Face presence's card
FACE_HOLD_S = 30.0  # each hold lasts this long (a crash can't keep the camera), renewed every FACE_RENEW_S
FACE_RENEW_S = 10.0
FACE_BEFORE_S = 0.5  # a frame this soon before the stretch began counts (frames come about a second apart)
FACE_AFTER_S = 1.5  # a frame this soon after it ended counts
FACE_SLOW_S = 2.0  # no frame in the stretch at all (3 s apart on battery): wait this much longer for one
NO_FACE = "no one facing it nearby"
BLIND = "the camera can't see: not answering by voice"
LOOK_FRESH_S = 4.0  # (look_to_talk) a look counts as now this long after its frame (1 s apart, 3 s on battery)
FACE_FREE = ("the wake word", TAPPED)  # rules a face isn't needed for (told off never opens anything, so it needs none)
# (0.16.8, voice.listen.own_voice) rules the owner's own voice is enough for
VOICE_ENOUGH = (LOOKED, "right after it was called", "the conversation goes on", "it follows the conversation",
                "an answer to what it said", "barged in")  # fmt: skip
WARM = ("warm",)  # (warm_up) the hearing thread's own item: warm the transcriber there, never beside a turn
WARM_BRAIN_S = 600  # (warm_brain) at most this often
FAST_BRAINS = ("same", "local", "fastest")
JUDGED_S = 15.0  # (0.9.2, fast_live) the local model's answer at a pause is reused this long
TOLD_SPOKE_S = 10.0  # (0.9.0) told off this soon after a line it said by itself: about that line (gate.TOLD_S)
TALK_MAX = 400  # (after_talk) text lines kept for one conversation at most
BROKEN_S = 600.0  # (voice.degrade.piper) a speech engine that failed isn't tried again for this long
UNASKED_S = 600.0  # (mirror_to_chat) a typed turn this soon after an unasked spoken line is told about it
LOST = "Sorry, I lost you there. Say that again?"  # (0.9.2, voice.listen.stage_deadline_s)
SAID_YES = re.compile(r"^(?:yes|yeah|yep|sure|ok(?:ay)?|right|go ahead|do it|please do)\b", re.I)  # (0.9.1) spoken_yes
SAID_NO = re.compile(r"^(?:no|nope|nah|don'?t|not now|cancel|stop)\b", re.I)
SAID_DONE = re.compile(r"^(?:done|ok(?:ay)?|got it|thanks|thank you|yes|yeah|will do|on it|did it)\b", re.I)
SPOKEN_WAIT_S = 8.0  # (0.9.1) a spoken answer is waited for this long after the question
CHECKIN_OFFER_S = 120  # (0.9.1, L35) a yes this soon after the greeting's offer of the waited check-in takes it
READ_IT = re.compile(  # (0.9.0) a yes to the greeting's offer of the answers held while you were away
    r"^\s*(?:yes|yeah|yep|sure|ok(?:ay)?|go ahead|please|read (?:it|them)(?: out)?)(?:[\s,]+please)?[\s.!]*$", re.I
)


class Speaker:
    """Speaks text a piece at a time (a sentence, or short ones joined: shape.join): the next piece is made while this
    one plays, so speech starts as soon as the first piece is ready."""

    def __init__(self, v: Voice):
        self.v = v
        self.lock = threading.Lock()
        self.busy = False
        self.until = 0.0  # it finished speaking at (monotonic) + a short tail: the microphone ignores until then
        self.player = None
        self._cancel = threading.Event()  # stop()/mute: ends the sentence loop
        self._held = threading.Event()  # (barge-in) hold(): quiet for now; release() says the cut piece again
        self._go = threading.Event()  # release() or stop() while held
        self._piece: threading.Event | None = None  # the piece playing now: the stop an output is handed
        self._ahead: list[tuple[threading.Event, threading.Event, dict]] = []  # (0.9.2) (stop, played, result)
        self._ahead_end = 0.0  # (0.9.2) when the last of them will have played (monotonic, estimated)
        self._outputs: list[list] = []  # [fn, failed already], newest first (add_output)
        self._here = (
            False  # (0.16.1) the last piece played on this computer (an add-on's output there, but not taking it)
        )
        self._out_lock = threading.Lock()  # registration only; never held while sound plays
        self.turn: dict | None = None  # (timing) the turn the next say() answers (Voice._portal_speak)
        self._turn: dict | None = None  # the turn being spoken now: its first sound made and playing are stamped
        self.stage = outstage.Stage()  # (0.16.3) the output stage of the answer being said; drain() ends it
        self._said = bytearray()  # (0.16.3) the answer's last SAID_S of sound, handed to this computer's player
        self._unplayed = 0.0  # and how much of it hadn't sounded when hold() cut it

    def add_output(self, fn: Output) -> Callable[[], None]:
        entry = [fn, False]
        with self._out_lock:
            self._outputs.insert(0, entry)
        self._here = False  # (0.16.1) the next piece goes there, until it says it can't

        def remove() -> None:
            with self._out_lock:
                self._outputs[:] = [e for e in self._outputs if e is not entry]  # by identity: fn may be added twice

        return remove

    def say(self, text: str, wait: bool = True, rate: float | None = None) -> tuple[bool, str]:
        """rate: this one utterance's speed in place of voice.speak.rate (Brain's register: what it says unasked)."""
        tts, why = self.v.tts()
        if tts is None:
            return False, why
        if not wait:
            threading.Thread(target=self._speak_on, args=(tts, text, rate), name="voice-say", daemon=True).start()
            return True, "Speaking."
        self._speak_on(tts, text, rate)
        return True, "Spoken."

    def _speak_on(self, tts, text: str, rate: float | None = None) -> None:
        """(0.9.2, voice.degrade.piper) _speak; when the engine failed part way, what wasn't said yet goes to the next
        rung (Piper, if it's set up) once; with none, it's on screen already."""
        self.v.after_failure = ""
        self._speak(tts, text, rate)
        rest, self.v.after_failure = self.v.after_failure, ""
        if rest:
            alt, _why = self.v.tts()
            if alt is not None and alt is not tts:
                self._speak(alt, rest, rate)

    def _speak(self, tts, text: str, rate: float | None = None) -> None:
        limit = int(self.v.setting("speak.max_chars") or 800)
        parts = shape_mod.sentences(text, numbers=bool(self.v.setting("speak.numbers_as_words")))
        out, n = [], 0
        for p in parts:
            if n + len(p) > limit and out:
                out.append("The rest is on screen.")
                break
            out.append(p)
            n += len(p)
        if self.v.setting("speak.join_sentences"):
            out = shape_mod.join(out)
        out = shape_mod.first_short(out)  # (0.9.2, a fix) a long first sentence: its first clause goes first
        if not out:
            return
        try:  # barge-in: what it's about to say (the echo's words), and its own voice print made if wanted
            self.v.barge.speaking(out)
        except Exception:
            pass
        with self.lock:
            self.busy = True
            self._cancel.clear()
            self._held.clear()
            self._turn, self.turn = self.turn, None
            pool = ThreadPoolExecutor(1, thread_name_prefix="voice-tts")
            base = getattr(tts, "rate", None)
            if rate and base is not None:  # one utterance only: put back below, under the same lock
                tts.rate = rate
            made = -1  # (0.9.2) the piece the engine failed to make, if it did
            try:
                make = getattr(tts, "start", tts.synth)  # (0.16.9, live_voice) a line as it's made, not once it is
                fut = pool.submit(make, out[0])
                for i in range(len(out)):
                    made = i
                    pcm, sr = fut.result()
                    made = -1
                    fast.stamp(self._turn, "audio")
                    if i + 1 < len(out):
                        rest = pause_after(tts, out[i], sr)
                        fut = pool.submit(make, out[i + 1])
                        pcm = pcm + rest if rest else pcm
                    if self._cancel.is_set():
                        break
                    if i and self.v.gone():  # (0.9.0, stop_when_gone) you've left: an answer's rest waits for you
                        if self.v.spoken_why in ("", "voice.read_all"):  # not a greeting or an add-on's line
                            self.v.hold_answer(" ".join(p for p in out[i:] if p != "The rest is on screen."))
                        break
                    if not self.say_made(pcm, sr, out[i], " ".join(out[:i])):
                        break
            except Exception as e:
                self.v.app.events.emit("voice_failed", part="speaking", error=f"{type(e).__name__}: {e}"[:300])
                rest = [p for p in out[made:] if p != "The rest is on screen."] if made >= 0 else []
                if rest and self.v.engine_failed(tts):  # (0.9.2, voice.degrade.piper) the rest, by the next rung
                    self.v.after_failure = " ".join(rest)
            finally:
                getattr(tts, "stop", lambda: None)()  # (0.16.9) a line still being made that nobody will hear
                pool.shutdown(wait=False, cancel_futures=True)
                if rate and base is not None:
                    tts.rate = base
                self.drain()  # (0.9.2) pieces handed ahead to a gapless output play out first
                self.v.captions.end()
                self._turn = None
                self.busy = False
                self.until = time.monotonic() + 0.4

    def ack(self, pcm: bytes, sr: int, turn: dict | None = None) -> bool:
        """(voice.speak.ack) A short sound through the same outputs, only when nothing else is being said; the
        microphone is held while it plays, as for speech. False when the speaker was busy."""
        if not self.lock.acquire(blocking=False):
            return False
        try:
            self.busy = True
            self._cancel.clear()
            fast.stamp(turn, "ack")
            self._play(pcm, sr)
            return True
        finally:
            self.drain()
            self.busy = False
            self.until = time.monotonic() + 0.4
            self.lock.release()

    def say_made(self, made, sr: int, text: str, before: str = "") -> bool:
        """(0.16.9) A piece of speech, made (bytes) or still being made (reader.Line: played as it comes). before: what
        was said of this answer already (the captions)."""
        if isinstance(made, bytes | bytearray):
            return self.say_piece(made, sr, text)
        from kurooto.modules.voice.reader import CHARS_S

        n, words = 0, f"{before} {text}".strip()
        while pcm := made.take(self.dry):
            n += len(pcm)
            done = made.over and not made.buf
            upto = len(text) if done else min(len(text), int(n / 2 / sr * CHARS_S))
            self.v.captions.words(words, len(words) - len(text) + upto, len(pcm) / 2 / sr, self._lead())
            if not self.say_piece(pcm, sr):
                return False
        return not self._cancel.is_set()

    def say_piece(self, pcm: bytes, sr: int, text: str = "") -> bool:
        """One piece of speech in a sentence loop (_speak, fast.Stream), its waveform shown as it plays, and its words
        (text) as they're said (captions.py). Cut off by
        hold() (barge-in), it waits there: release() says the piece again from its start, stop() ends. False: stopped,
        nothing more is said."""
        again = False
        while True:
            if self._held.is_set() and not self._wait_held():
                return False
            if self._cancel.is_set():
                return False
            self.v.publish("voice_speak", samples=shape_mod.from_pcm(pcm, sr), rate=shape_mod.RATE)
            if text:
                self.v.captions.piece(text, len(pcm) / 2 / max(1, sr), self._lead(), again)
            if not again:
                self._said += pcm
                del self._said[: max(0, len(self._said) - int(SAID_S * sr) * 2)]
            self._play(pcm, sr)
            again = True
            if self._cancel.is_set():
                return False
            if self._here and (n := int(self._unplayed * sr) * 2) > len(pcm):
                pcm = bytes(self._said[-n:])  # (0.16.3) pieces before this one were still waiting: they were cut too
            piece = self._piece
            if not (self._held.is_set() and piece is not None and piece.is_set()):
                return True  # played out (a hold that came after it is waited for before the next piece)

    def _wait_held(self) -> bool:
        """Held: wait for release() or stop(); never settled within HOLD_MAX_S, it ends as a stop would."""
        if not self._go.wait(HOLD_MAX_S):
            self._cancel.set()
        self._held.clear()
        self._go.clear()
        return not self._cancel.is_set()

    def _lead(self) -> float:
        """(0.16.1) How long until a piece handed over now starts to sound: what was handed over before it plays
        first."""
        if self._here or not self._outputs:
            lead = getattr(self.player, "lead", None)
            return lead() if lead is not None else 0.0
        return max(0.0, self._ahead_end - time.monotonic())

    def dry(self) -> float | None:
        """(0.16.1) How soon this computer's player has nothing left to play (a little early); None: it takes a piece
        at a time, so a whole one is worth waiting for."""
        lead = getattr(self.player, "lead", None) if self._here else None
        return None if lead is None else max(0.02, lead() - 0.08)

    def starved(self) -> bool:
        """(0.16.3) Between two pieces of an answer, this computer's player has already run out of sound."""
        lead = getattr(self.player, "lead", None) if self._here else None
        return lead is not None and lead() <= 0.0

    def _play(self, pcm: bytes, sr: int) -> None:
        """One sentence: the newest output that takes it, else this computer's speakers. Runs inside _speak (busy),
        so holding() covers an output's whole play exactly as the Player's."""
        pcm = self.v.out_stage(pcm, sr)  # (0.9.2) levelling, the room's gain, the limiter; silent: nothing
        if not pcm:
            return
        piece = threading.Event()
        if self._cancel.is_set() or self._held.is_set():
            piece.set()
        self._piece = piece
        with self._out_lock:
            outs = list(self._outputs)
        remote = bool(outs) and not self._here
        try:  # barge-in: what's played and when, for the echo's expected level (numbers only); an add-on's later
            self.v.barge.played(pcm, sr, remote=remote, lead=self._lead())
        except Exception:
            pass
        try:  # (0.9.3) echo cancelling: exactly what's played, as its reference (memory only)
            self.v.aec_reference(pcm, sr, outs, remote)
        except Exception:
            pass
        fast.stamp(self._turn, "play")  # (timing) handed to an output, or to this computer's player, now
        for entry in outs:
            if piece.is_set():
                return
            ahead = float(getattr(entry[0], "ahead_s", 0) or 0)
            if ahead > 0:  # (0.9.2) gapless: handed over before the piece playing ends
                got = self._play_ahead(entry, pcm, sr, piece, ahead)
                if got is not False:
                    self._here = False
                    return
                continue
            try:
                if entry[0](pcm, sr, piece):
                    self._here = False
                    return
            except Exception as e:  # counts as "can't now"; told once per output, not per sentence
                if not entry[1]:
                    entry[1] = True
                    self.v.app.events.emit("voice_failed", part="output", error=f"{type(e).__name__}: {e}"[:300])
        if piece.is_set():  # stopped or held while an output played: not finished here instead
            return
        want = str(self.v.setting("audio.backend") or "auto")
        if self.player is None or getattr(self.player, "choice", want) != want:  # a changed backend: a new Player
            from kurooto.modules.voice.audio import Player

            self.player = Player(want)
        self._here = True
        getattr(self.player, "say", self.player.play)(pcm, sr)  # (0.16.1) joined to the piece before; drain() ends it

    def _play_ahead(self, entry: list, pcm: bytes, sr: int, piece: threading.Event, ahead: float) -> bool | None:
        """(0.9.2) One piece to a gapless output (add_output's ahead_s): its call runs on a thread of its own, and this
        returns `ahead` seconds before the piece ends, so the next one is handed over while it plays. False: it
        couldn't (refused or raised before that time): the next output plays it."""
        done, res = threading.Event(), {}

        def run() -> None:
            try:
                res["ok"] = bool(entry[0](pcm, sr, piece))
            except Exception as e:
                res["ok"] = False
                if not entry[1]:
                    entry[1] = True
                    self.v.app.events.emit("voice_failed", part="output", error=f"{type(e).__name__}: {e}"[:300])
            finally:
                done.set()

        self._ahead.append((piece, done, res))
        threading.Thread(target=run, name="voice-out", daemon=True).start()
        now = time.monotonic()
        was = self._ahead_end
        self._ahead_end = max(now, was) + len(pcm) / 2 / max(1, sr)  # it starts when those before it end
        done.wait(max(0.0, self._ahead_end - ahead - now))
        if done.is_set() and not res.get("ok"):
            self._ahead = [a for a in self._ahead if a[1] is not done]
            self._ahead_end = was
            return False
        return True

    def drain(self, max_s: float = 30.0) -> None:
        """(0.9.2) Wait for every piece handed ahead to a gapless output to have played (or been stopped): until then
        it is still speaking. (0.16.1) This computer's player too."""
        self.stage = outstage.Stage()
        self._said.clear()
        end = time.monotonic() + max_s
        for _stop, done, _res in list(self._ahead):
            done.wait(max(0.0, end - time.monotonic()))
        self._ahead.clear()
        self._ahead_end = 0.0
        finish = getattr(self.player, "finish", None)
        if finish is not None:
            finish()

    def stop(self) -> None:
        self._cancel.set()
        self._go.set()
        self._cut_piece()

    def hold(self) -> None:
        """(barge-in) Quiet at once, but not over: release() says the piece that was cut again from its start and goes
        on; stop() ends it. Nothing being said: nothing happens."""
        if not self.busy:
            return
        self._go.clear()
        self._unplayed = self._lead() if self._here else 0.0
        self._held.set()
        self._cut_piece()

    def held(self) -> bool:
        return self._held.is_set()

    def release(self) -> None:
        """(barge-in) What cut in wasn't for it: carry on from the piece that was cut."""
        if self._held.is_set():
            self._go.set()

    def _cut_piece(self) -> None:
        piece = self._piece
        if piece is not None:
            piece.set()
        for stop, _done, _res in list(self._ahead):  # (0.9.2) pieces handed ahead to a gapless output
            stop.set()
        if self.player is not None:
            self.player.stop()
        self.v.captions.cut()
        self.v.aec_cut()  # (0.9.3) what wasn't played isn't the echo's reference

    def holding(self) -> bool:
        return self.busy or time.monotonic() < self.until


def _speech_s(flags: bytes, seconds: float) -> float:
    """Seconds of speech in a stretch from its per-frame flags (all of it when there are none)."""
    return sum(1 for f in flags if f) * 512 / 16000 if flags else seconds


def _seed(out) -> float | None:
    """(0.9.3) An output's measured echo delay (ms): its echo_delay_ms, a number or a function giving one."""
    got = getattr(out, "echo_delay_ms", None)
    try:
        got = got() if callable(got) else got
        return float(got) if got is not None and float(got) > 0 else None
    except Exception:
        return None


def _gated(app, fn):
    """(0.8.13) The nightly learner runs while you sleep (learn.py); (0.8.16) through Brain's body gate like its own
    heavy work (mind/senses/intero.py: it waits while your own work holds the machine, a call or the battery)."""
    try:
        from kurooto.mind.senses import intero
    except ImportError:
        return fn()
    return intero.gated(app, "voice:learn", "cpu", fn, nightly=True)


class Voice(Module):
    id = "voice"
    title = "Voice: talk and listen"
    description = (
        "Kurooto speaks with a voice made on this computer and, if you turn listening on, hears you: a local model "
        "tells noise and people talking from you talking to it."
    )
    privacy = (
        "Speaking and listening run on this computer; sound is never saved. Only what you say to Kurooto (its name, "
        "the conversation it's in, or the local model's judgement) goes to the AI you picked; the rest is dropped."
    )
    heavy = True  # on battery in saver mode, listening waits for the charger
    setup_notes = (
        (
            "Fetch the voice and listening parts (Python packages into Kurooto's own folder, and the models)",
            "dashboard → Features → Voice: talk and listen → Set up",
            "turn Voice off; delete the voice folder in Kurooto's app folder (`kurooto paths`, app)",
        ),
        (
            "A microphone, for listening (voice.listen.on); your system's sound settings pick the default",
            "your system's sound settings",
            "voice.listen.on off, or /voice mute",
        ),
    )

    def __init__(self, app: App):
        super().__init__(app)
        self.parts = Parts(app.paths.app / "voice", app.paths.app)
        self.file = app.paths.state / "voice.json"
        self._hushed = False  # (0.15.0) muted by something else than you (an add-on): memory only
        self._hushes: deque = deque(maxlen=FLAPS)  # when it was (monotonic)
        self._hush_deaf = 0.0  # it isn't listened to until then
        self.speaker = Speaker(self)
        self.portal = Portal(
            send=self.ask_brain,
            speak=self._portal_speak,
            publish=self.publish,
            close_s=float(self.setting("listen.close_s") or 8),
            on_change=self._portal_changed,
            listening=lambda: self.listener is not None and self.listener.running(),
        )
        self.listener = None
        self.learner = Learner(app.paths.state / "voice")  # (0.8.13) the gate's learned veto: learn.py
        self._pending: dict | None = None  # the last addressed turn, until it's known how it went (memory only)
        self.misfires = 0  # told off since start (a count)
        self.heard = {NOISE: 0, CHATTER: 0, ADDRESSED: 0}  # counts since Kurooto started; never what was said
        self.last_state: dict = {"state": "off", "portal": False, "listening": False, "why": ""}
        self._guest_hi = False  # (voice.addons.guest_name) this conversation's guest was greeted by name
        self.blocked_why = "off"
        self._tts = None
        self._tts_key: tuple = ()
        self._tts_lock = threading.Lock()
        self._stt = None
        self._stt_key: tuple = ()
        self._jobs: dict[str, threading.Event] = {}
        self._watching = False
        self._work: queue.Queue = queue.Queue(maxsize=3)
        self._worker: threading.Thread | None = None
        self._mic: tuple[float, tuple] = (0.0, (None, ""))
        self._level_buf = bytearray()
        self.mic_error = ""
        self._retry_at = 0.0
        self.voiceid = VoiceID(self)  # (voice id) the owner's voice: voiceid.py
        self.barge = Barge(self)  # talking over it while it speaks: barge.py
        self.captions = Captions(self)  # (0.16.1) what it says, on screen as it says it: captions.py
        self.aec = None  # (0.9.3, voice.listen.aec) the listener's echo canceller (aec.py), while listening
        self.aec_why = ""  # why it isn't running ("" when it is, or it's off)
        self.early = fast.Early(self)  # (voice.listen.early, 0.8.17) the words written out at a first pause
        self._once: dict | None = None  # listen_once's hold: the next stretch goes to it, not to hear()
        self._once_lock = threading.Lock()  # one holder at a time
        self._face_hold_at = 0.0  # (need_face) when the camera hold was last renewed; 0: not held
        self._faced = False  # (need_face) face_check saw a face close and facing it for the turn being checked
        self._face_sleep = time.sleep  # (need_face) waiting for a frame; tests replace it
        self.face_counts = {"no_face": 0, "blind": 0}  # (need_face) turns it turned down since start: counts only
        self._turn_t: dict | None = None  # (0.8.16, fast.py) the turn being heard and answered now: its times
        self.timings: deque = deque(maxlen=fast.KEEP)  # (timing) the last turns' times, numbers only
        self.fastpick = fast.FastPick()  # (fast_brain fastest) which AI answered plain chat quickest lately
        self._stream: fast.Stream | None = None  # (stream) the answer being spoken as it's written
        self._ack_sounds: dict = {}  # (ack) the tone, and the word as the voice says it, made once
        self._ack_sleep = time.sleep  # tests replace it
        self._warmed: set = set()  # (warm_up) the engines warmed since they were loaded
        self._brain_warm_at = 0.0
        self._look_used: float | None = None  # (look_to_talk) the run of looks that opened it (or found it open)
        self.look_count = 0  # (look_to_talk) conversations a look opened since start: a count
        self.live = Live(self)  # (voice.listen.live, 0.8.17) your own turns answered by Gemini Live: live.py
        self.spoken_why = ""  # (0.9.0) the Calm reason of what it's saying by itself now ("" for an answer to you)
        self.held_answers: deque = deque(maxlen=10)  # (0.9.0) answers not read while you were away (memory only)
        self._unasked: tuple[float, str] | None = None  # (0.9.0, mirror_to_chat) its last unasked line, for Chat
        self._talk: list[dict] = []  # (0.9.0, after_talk) this conversation's text lines, yours and its (memory only)
        # (0.9.1, calls.desk_first) a call taken at the desk: since, reason, script; and (L35) the check-in the
        # greeting offered, with when
        self.desk_calling: dict | None = None
        self._checkin_offer: tuple[str, float] | None = None
        self.room = Room(self, app.paths.state / "voice" / "room.json")  # (0.9.2) room modes: room.py
        self.after_failure = ""  # (0.9.2, voice.degrade.piper) what a failed engine didn't say, for the next rung
        self._broken: dict[str, float] = {}  # (voice.degrade.piper) engine -> failed at (monotonic)
        self._alt_tts = None  # (voice.degrade.piper) Piper standing in, loaded once
        self.voice_rung = ""  # (voice.degrade) "" as chosen, "piper" standing in, "captions" (no voice)
        self.ears_lost = 0  # (voice.degrade.ears) times the named microphone was lost since start (a count)
        self.trace = trace.Trace()  # (0.9.2, voice.listen.trace) the last turns' rows, numbers only: turn_log
        self._rec: dict | None = None  # the row of the stretch being heard, on the hearing thread (_rec_tid)
        self._rec_tid = 0
        self._face_word = trace.FACE_UNCHECKED  # (trace) the face check's state for the turn being checked
        self.lost_count = 0  # (0.9.2, stage_deadline_s) turns said "lost you" to since start
        self._judged: dict = {}  # (0.9.2, fast_live) the local model's answers at a pause: prompt -> (answer, at)
        self._judged_lock = threading.Lock()
        self._judging: dict = {}  # (fast_live) prompts being judged now -> an Event
        self._stretch_at: float | None = None  # (fast_live) when the stretch being heard began
        self._early_who = None  # (fast_live) Early's thread: the verdict _early_text just made
        self._early_job: dict | None = None  # (0.15.0) and the pause it's for

    # ------------------------------------------------------------------------------------- 0.9.2: room modes
    def setting(self, key: str, default=None):
        """A Voice setting as saved, tightened by the room mode (room.py: a mode never loosens one)."""
        v = super().setting(key, default)
        room = getattr(self, "room", None)  # (during __init__ there's none yet)
        return room.tighten(key, v) if room is not None else v

    def room_mode(self) -> str:
        """(0.9.2) The add-on hook (the Body face shows it): the room mode now, "alone", "company", "night" or
        "silent"; "" while room modes are off (voice.room_modes.on). room_status() has the rest (until when, by)."""
        return self.room.mode() if self.room.on() else ""

    def room_status(self) -> dict:
        """(0.9.2) {"on", "mode", "label", "what", "until" (a time.time(), or None), "until_hm", "by", "modes",
        "spoken"}: words and times only (GET /api/voice's "room", the phone's Today)."""
        return self.room.status()

    def set_room_mode(self, mode: str, source: str = "body", hours: float | None = None) -> bool:
        """(0.9.2) The add-on hook (the Body face's long-press, which calls it only while Face presence sees the
        owner): set the room mode, "alone", "company", "night" or "silent"; "" (or "alone") ends one. True when it
        was set; False for an unknown mode or room modes off. Only tightens, ends by itself (hours, else the mode's
        own). The event voice_room {mode, by, was} and the pages' voice_room message follow every change."""
        return self.room.set(mode or "alone", by=source, hours=hours)[0]

    def out_stage(self, pcm: bytes, sr: int) -> bytes:
        """(0.9.2) Every piece of sound on its way out (outstage.py), with the room's gain; b"" while silent."""
        try:
            if self.room.silent():
                return b""
            return self.speaker.stage.process(pcm, sr, self.room.gain_db())
        except Exception as e:  # a fix must never stop it speaking
            self.app.events.emit("voice_failed", part="output stage", error=f"{type(e).__name__}"[:100])
            return pcm

    def _cmd_room(self, msg: Incoming | None, arg: str) -> str:
        """/room [alone|company|night|silent] [2h|30m]: typed (Telegram, the phone app's chat, the dashboard)."""
        from kurooto.modules.voice import room as room_mod

        words = (arg or "").strip().split()
        if not words:
            st = self.room.status()
            if not st["on"]:
                return "Room modes are off (voice.room_modes.on)."
            head = f"Room: {st['label'].lower()}" + (f" until {st['until_hm']}" if st["until_hm"] else "")
            return (f"{head} ({st['what']}).\n/room alone, company, night or silent, and a length if you like "
                    "(/room silent 30m); a mode ends by itself.")  # fmt: skip
        hours = room_mod.hours_of(words[1]) if len(words) > 1 else None
        if len(words) > 1 and hours is None:
            return "/room <mode> [length], e.g. /room night or /room silent 30m"
        return self.room.set(words[0], by=(getattr(msg, "via", "") or "typed") if msg is not None else "typed",
                             hours=hours)[1]  # fmt: skip

    # ------------------------------------------------------------------------------------- 0.9.2: degrade
    def _degrades(self, part: str) -> bool:
        return bool(super().setting(f"degrade.{part}"))

    def engine_failed(self, tts) -> bool:
        """(voice.degrade.piper) The engine failed while speaking: not tried again for BROKEN_S. True when there's a
        next rung to say the rest."""
        name = getattr(tts, "name", "")
        if not self._degrades("piper") or name != "kokoro":
            return False
        self._broken["kokoro"] = time.monotonic()
        return True

    def ears_device(self) -> str:
        """(0.9.2) The microphone listening now: voice.listen.device, or "" (this computer's default) while the named
        one is lost (voice.degrade.ears). Voice ID uses the print made on this one."""
        mic = getattr(self.listener, "mic", None) if self.listener is not None else None
        if mic is not None and getattr(mic, "lost", False):
            return ""
        return str(super().setting("listen.device") or "")

    def _ears_changed(self, state: str) -> None:
        """(voice.degrade.ears) From ears.py's thread: the named microphone lost or back. When and which only."""
        if state == "lost":
            self.ears_lost += 1
        self.app.events.emit("voice_ears", state=state)
        self.publish("voice_ears", state=state, line=self.degrade_line())

    def degrade_line(self) -> str:
        """(voice.degrade) The rung it's on, for /voice and /health: "" when everything is as chosen."""
        out = []
        mic = getattr(self.listener, "mic", None) if self.listener is not None else None
        if mic is not None and getattr(mic, "lost", False):
            out.append("ears source lost: listening through this computer's microphone")
        if self.voice_rung == "piper":
            out.append("Kokoro failed: speaking with Piper")
        elif self.voice_rung == "captions":
            out.append("no voice: answers on screen only")
        return "; ".join(out)

    # ------------------------------------------------------------------------------------------- the parts
    def wants(self) -> list[str]:
        """The parts the switches as they are need: "pkg:<key>" and "model:<key>" (parts.py)."""
        keys = []
        engine = self.setting("speak.engine") or "kokoro"
        if super().setting("speak.on") and engine in ("kokoro", "piper"):  # as saved: silent mode needs them later
            keys += ["pkg:audio", f"pkg:{engine}", f"model:{engine}"]
        if self.setting("listen.on"):
            size = self.setting("listen.stt_model") or "base"
            keys += ["pkg:audio", "pkg:listen", "model:vad", f"model:whisper-{size if size in STT_MODELS else 'base'}"]
            if str(self.setting("listen.wake_word") or "").strip():  # your own model: openWakeWord to run it
                keys += ["pkg:wake", "model:wake-common"]
        if self.setting("speaker_id.on"):  # (voice id) listening's parts (enrolment checks the phrase) and the model
            size = self.setting("listen.stt_model") or "base"
            keys += ["pkg:audio", "pkg:listen", "model:vad", f"model:whisper-{size if size in STT_MODELS else 'base'}"]
            keys += ["pkg:voiceid", f"model:{self.voiceid.model_part()}"]
        return list(dict.fromkeys(keys))

    def ready(self) -> tuple[bool, str]:
        missing = self.parts.missing(self.wants())
        if missing:
            return False, f"needs setting up (downloads about {self.parts.size_gb(missing):g} GB)"
        return True, ""

    def setup(self, progress=print) -> tuple[bool, str]:
        if self.setting("listen.on"):
            from kurooto.modules.voice.audio import microphone

            has, name = microphone()
            if has is False:
                progress(f"✗ {name}: listening needs a microphone; speaking is set up anyway")
        from kurooto.core.prereqs import Prereqs

        free = lambda: Prereqs.free_gb(self.parts.root)  # noqa: E731
        return self.parts.install(self.wants(), progress, free_gb=free)

    def health(self) -> tuple[bool, str]:
        ok, why = self.ready()
        if not ok:
            return ok, why
        if self.setting("listen.on"):
            has, name = self.microphone()
            if has is False:
                return False, name
            if self.mic_error:
                return False, f"the microphone stopped: {self.mic_error}"
        vid = self.voiceid.health()  # (voice id) on but no voice print, its key unreadable, its model failed
        if vid is not None:
            return vid
        return True, self.line()

    def health_check(self):
        from kurooto.core.health import Check

        def probe(net: bool):
            ok, why = self.health()
            return ok, why

        return Check("voice", "Voice", module="voice", probe=probe, help="Features → Voice: talk and listen → Set up")

    def line(self) -> str:
        """One line for /health and /voice: what it does now."""
        engine = self.setting("speak.engine") or "kokoro"
        whose = "Gemini Live's voice" if self.setting("speak.live_voice") else engine.capitalize()
        speak = f"speaks with {whose}" if self.setting("speak.on") and engine != "off" else "silent"
        vid = self.voiceid.line()  # (voice id) its state, on the being's ear too
        tail = f"; {vid}" if vid else ""
        learned = self.learned_line()
        if learned:
            tail += f"; {learned}"
        judge_ok, judge_why = self.judge_state()  # (0.9.3) a local judge that silently can't run is said
        for extra in (self.room.line(), self.degrade_line(), self.aec_line(), judge_why if judge_ok is False else ""):
            if extra:
                tail += f"; {extra}"
        if not self.setting("listen.on"):
            return f"{speak}; not listening (voice.listen.on is off){tail}"
        if self.blocked_why:
            return f"{speak}; not listening: {self.blocked_why}{tail}"
        own = " or your wake word" if str(self.setting("listen.wake_word") or "").strip() else ""
        face = self.face_line()
        face = f"; {face}" if face else ""
        if not self._look_why():
            face += f"; looking at it opens a conversation ({self._look_by()[1]})"
        return f"{speak}; listening here (its name{own} wakes it){face}{tail}"

    def face_line(self) -> str:
        """(need_face) "" when it doesn't apply; else whether the camera sees, and the fallback when it can't."""
        state, why = self.face_gate()
        if state == "off":
            return ""
        if state == "on":
            return "answers only someone facing it"
        rules = "using voice rules" if self._fallback() == "voice" else "not answering by voice"
        return f"needs a face: camera paused ({why}), {rules}" if why else f"needs a face: camera not looking, {rules}"

    def learned_line(self) -> str:
        """(0.8.13) What the gate learned, numbers only ("" with nothing learned or learn_nightly off)."""
        if not self.setting("listen.learn_nightly"):
            return ""
        st = self.learner.status()
        if not st["rows"] and not self.misfires:
            return ""
        acting = "acting" if st["active"] else "not acting yet"
        return (f"learned from {st['rows']} turns ({st['misfires']} misfires), {acting}; "
                f"{self.misfires} told off and {st['vetoes']} held back since start")  # fmt: skip

    def microphone(self) -> tuple:
        at, res = self._mic
        if at == 0 or time.monotonic() - at > MIC_CHECK_S:
            self.parts.importable()
            from kurooto.modules.voice.audio import microphone

            res = microphone()
            self._mic = (time.monotonic(), res)
        return res

    # ------------------------------------------------------------------------------------------- engines
    def tts(self):
        """The speech engine: (engine, "") or (None, why not). (0.16.9) With voice.speak.live_voice Gemini Live's voice,
        the engine here behind it (reader.py)."""
        here, why = self._tts_here()
        return self.live.reader.over(here), why

    def tts_key(self) -> tuple:
        """Whose voice speaks now: what's kept of its sound goes by this."""
        return (*self._tts_key, *self.live.reader.key())

    def _tts_here(self):
        """The speech engine on this computer, loaded once."""
        if not self.setting("speak.on"):
            return None, "speaking is off (voice.speak.on)"
        engine = self.setting("speak.engine") or "kokoro"
        if engine not in ("kokoro", "piper"):
            return None, "no speech engine (voice.speak.engine is off)"
        if self.parts.missing([f"pkg:{engine}", f"model:{engine}"]):
            return None, f"{engine.capitalize()} isn't set up yet (Features → Voice → Set up)"
        key = (engine, self.setting("speak.voice") or "", float(self.setting("speak.rate") or 1.0))
        broke = self._broken.get(engine)
        if broke is not None and time.monotonic() - broke < BROKEN_S:
            got, why = None, f"{engine.capitalize()} failed a moment ago"
        else:
            self._broken.pop(engine, None)
            with self._tts_lock:  # (warm_up) loaded once even when the warm-up and a turn ask at the same moment
                got, why = self._load_tts(engine, key)
        if got is not None or engine != "kokoro" or not self._degrades("piper"):
            self.voice_rung = ""
            return got, why
        if "didn't load" in why:  # not tried again on every sentence
            self._broken["kokoro"] = time.monotonic()
        return self._piper_rung(key, why)

    def _piper_rung(self, key: tuple, why: str):
        """(0.9.2, voice.degrade.piper) Kokoro can't: Piper, only when it's already set up (nothing is fetched)."""
        if self.parts.missing(["pkg:piper", "model:piper"]):
            if self.voice_rung != "captions":
                self.app.events.emit("voice_rung", rung="captions")
            self.voice_rung = "captions"
            return None, why
        with self._tts_lock:
            if self._alt_tts is None or getattr(self._alt_tts, "rate", None) != key[2]:
                try:
                    self.parts.importable()
                    from kurooto.modules.voice import audio

                    self._alt_tts = audio.Piper(self.parts.path("en_US-lessac-medium.onnx"), key[2])
                except Exception as e:
                    self.app.events.emit("voice_failed", part="piper", error=f"{type(e).__name__}"[:100])
                    self._alt_tts = None
        if self._alt_tts is None:
            self.voice_rung = "captions"
            return None, why
        if self.voice_rung != "piper":
            self.app.events.emit("voice_rung", rung="piper")
        self.voice_rung = "piper"
        return self._alt_tts, ""

    def _load_tts(self, engine: str, key: tuple):
        if self._tts is None or self._tts_key != key:
            self.parts.importable()
            from kurooto.modules.voice import audio

            try:
                if engine == "kokoro":
                    self._tts = audio.Kokoro(
                        self.parts.path("kokoro-v1.0.onnx"), self.parts.path("voices-v1.0.bin"), key[1], key[2]
                    )
                else:
                    self._tts = audio.Piper(self.parts.path("en_US-lessac-medium.onnx"), key[2])
            except Exception as e:
                self.app.events.emit("voice_failed", part="speech engine", error=f"{type(e).__name__}: {e}"[:300])
                return None, f"{engine.capitalize()} didn't load: {type(e).__name__}"
            self._tts_key = key
        return self._tts, ""

    def stt(self):
        size = self.setting("listen.stt_model") or "base"
        size = size if size in STT_MODELS else "base"
        key = (size, self.setting("listen.language") or "", self.app.name)
        if self._stt is None or self._stt_key != key:
            self.parts.importable()
            from kurooto.modules.voice.audio import Whisper

            self._stt = Whisper(self.parts.path(f"whisper-{size}"), key[1], hint=self.app.name)
            self._stt_key = key
        return self._stt

    # -------------------------------------------------------------------------------------- the dashboard
    def publish(self, kind: str, **fields) -> None:
        """To open dashboard pages only, as {"t": "voice", "kind": ...}: never into the event log."""
        if kind == "voice_state":
            self.last_state = {k: fields.get(k) for k in ("state", "portal", "listening", "why")}
        live = getattr(self.app, "live", None)
        if live is not None:
            try:
                live.push({"t": "voice", "kind": kind, **fields})
            except Exception:
                pass

    def _portal_changed(self, is_open: bool, why: str) -> None:
        self.app.events.emit("voice_portal", open=is_open, why=why)  # when and why only, never words
        if not is_open:
            self.voiceid.portal_closed()  # (voice id) a guest's turns of this conversation are dropped
            self._guest_hi = False
            self.live.rest()  # (voice.listen.live) its Live session ends with the conversation, or is kept a while
            if self.portal.opened_why == "greeting":  # (0.9.0, face.greet.records) how the greeting went
                face = self.app.modules.get("face")
                if face is not None and hasattr(face, "greet_closed"):
                    face.greet_closed(self.portal.turns > 0)
            talk, self._talk = self._talk, []
            dc, self.desk_calling = self.desk_calling, None
            if dc is not None:  # (0.9.1) a call taken at the desk: its lines go where the call's would (its journal)
                calls = self.app.modules.get("calls")
                if calls is not None and hasattr(calls, "desk_done"):
                    threading.Thread(target=calls.desk_done, args=(dc["since"], talk, dc["reason"]),
                                     name="voice-desk-call", daemon=True).start()  # fmt: skip
                return
            if talk and self.setting("listen.after_talk"):  # (0.9.0) a talk at the desk, as a call's end has
                threading.Thread(target=self.after_talk, args=(talk,), name="voice-after-talk", daemon=True).start()

    def _level(self, frame: bytes) -> None:
        if not self.setting("listen.levels"):
            return
        self._level_buf += frame
        if len(self._level_buf) < 3200:  # 100 ms at 16 kHz
            return
        data, self._level_buf = bytes(self._level_buf), bytearray()
        live = getattr(self.app, "live", None)
        if live is not None and live.watched():
            self.publish("voice_level", levels=shape_mod.levels(data, 5), rate=shape_mod.RATE)

    def _heard_wave(self, audio: bytes | None) -> None:
        """A stretch that wasn't a turn (chatter, noise, not to it): its loudness outline only, never words, so the
        page's waveform moves for speech that wasn't for Kurooto too. Same switch as the live levels."""
        live = getattr(self.app, "live", None)
        if not audio or not self.setting("listen.levels") or live is None or not live.watched():
            return
        self.publish("voice_heard", samples=shape_mod.envelope(audio), addressed=False)

    def status(self) -> dict:
        s = self.setting
        missing = self.parts.missing(self.wants())
        player = ""
        if self.app.is_on(self.id):
            from kurooto.modules.voice.audio import Player

            self.parts.importable()
            player = Player.detect()
        face_state, face_why = self.face_gate()
        look_why = self._look_why()
        return {
            "on": self.app.is_on(self.id),
            **self.last_state,
            "muted": self.muted(),
            "blocked": self.blocked_why,
            "line": self.line(),
            "speak": {
                "on": bool(s("speak.on")),
                "engine": s("speak.engine"),
                "voice": s("speak.voice") or ("af_heart" if s("speak.engine") == "kokoro" else ""),
                "rate": s("speak.rate"),
                "live_voice": bool(s("speak.live_voice")),
                "what": s("speak.what"),
                "player": player,
                "speaking": self.speaker.busy,
            },
            "listen": {
                "on": bool(s("listen.on")),
                "wake_word": s("listen.wake_word"),
                "stt_model": s("listen.stt_model"),
                "close_s": s("listen.close_s"),
                "night": bool(s("listen.night")),
                "calls": bool(s("listen.calls")),
                "microphone": self.microphone()[1] if s("listen.on") and self.app.is_on(self.id) else "",
            },
            "engines": {
                "kokoro": not self.parts.missing(["pkg:kokoro", "model:kokoro"]),
                "piper": not self.parts.missing(["pkg:piper", "model:piper"]),
                "whisper": self.parts.has_package("listen"),
                "vad": self.parts.has_model("vad"),
                "wake": self.parts.has_package("wake"),
            },
            "missing": missing,
            "missing_gb": self.parts.size_gb(missing),
            "heard": dict(self.heard),
            "choices": {"voices": list(KOKORO_VOICES), "stt_models": list(STT_MODELS)},
            "speaker_id": {  # (voice id) counts and words only; GET /api/voice/id has the rest
                "on": self.voiceid.on(),
                "enrolled": self.voiceid.enrolled(),
                "who": dict(self.voiceid.who),
                "last": self.voiceid.last_word,
                "face_learned": self.voiceid.face_learned,
            },
            "learned": {**self.learner.status(), "on": bool(s("listen.learn_nightly")), "misfires_now": self.misfires},
            "barge_in": {"on": bool(s("listen.barge_in")), "since_start": self.barge.count},
            "aec": {
                "mode": self.aec_mode(),
                "why": self.aec_why,  # (0.9.3) numbers only
                **(self.aec.status() if self.aec is not None else {}),
            },  # fmt: skip
            "auto_gain": {"on": bool(s("listen.auto_gain")), **(g.status() if (g := self._gain()) else {})},
            "turns": self.turn_log if s("listen.trace") else [],  # (0.9.2) the last turns' rows, numbers only
            "live": self.live.status(),  # (0.9.2) prewarm, the breaker ("Live resting"), resume
            "lost": self.lost_count,
            "speed": {  # (0.8.16) the medians of the last turns' times, ms from your last word; the switches
                **self.speed(),
                "ack": s("speak.ack"),
                "stream": bool(s("speak.stream")),
                "fast_brain": s("listen.fast_brain"),
            },
            "need_face": {  # (0.8.13) words and counts only
                "on": bool(s("listen.need_face")),
                "state": face_state,
                "why": face_why,
                "fallback": self._fallback(),
                "held": bool(self._face_hold_at),
                "seen_s": self._face_seen_s(),  # seconds since a face close and facing it was last seen
                **self.face_counts,
            },
            "room": self.room_status(),  # (0.9.2) the room mode: words and times
            "degrade": {  # (0.9.2) the rung it's on: words and counts
                "ears": bool(super().setting("degrade.ears")),
                "piper": bool(super().setting("degrade.piper")),
                "ears_lost": bool(getattr(getattr(self.listener, "mic", None), "lost", False)),
                "ears_device": self.ears_device() if self.listener is not None else "",
                "losses": self.ears_lost,
                "voice": self.voice_rung or "as chosen",
                "line": self.degrade_line(),
            },
            "look_to_talk": {  # (0.8.17) words and numbers only
                "on": bool(s("listen.look_to_talk")),
                "state": "open" if self.portal.open and self.portal.looked else ("off" if look_why else "watching"),
                "why": look_why,
                "dwell_s": s("listen.look_dwell_s"),
                "yaw_deg": s("listen.look_yaw_deg"),
                "pitch_deg": s("listen.look_pitch_deg"),
                "away_s": s("listen.look_away_s"),
                "opened": self.look_count,
                "by": self._look_by()[0],  # (0.8.17) "eyes" (calibrated) or "head"
                "gaze": self._look_by()[2],  # Face presence's gaze status: words, a date, rounded degrees
            },
        }

    def shape(self, text: str) -> dict:
        """POST /api/voice/shape: the text's waveform outline (shape.py), from the speech engine when it's here."""
        text = (text or "")[: shape_mod.MAX_CHARS]
        words = bool(self.setting("speak.numbers_as_words"))  # the shape of what's said, numbers and all
        if self.app.is_on(self.id):
            tts, _why = self.tts()
            tts = getattr(tts, "here", tts)  # (0.16.9) an outline only: never sent to Google
            if tts is not None:
                try:
                    pcm = b""
                    sr = 24000
                    parts = shape_mod.sentences(text, numbers=words)
                    if self.setting("speak.join_sentences"):
                        parts = shape_mod.join(parts)
                    parts = parts or [text]
                    for i, part in enumerate(parts):
                        got, sr = tts.synth(part)
                        pcm += got + (pause_after(tts, part, sr) if i + 1 < len(parts) else b"")
                    if pcm:
                        return shape_mod.payload(shape_mod.from_pcm(pcm, sr), "tts")
                except Exception:
                    pass
        rate = float(self.setting("speak.rate") or 1.0)
        return shape_mod.payload(shape_mod.estimate(shape_mod.spoken(text, words), rate), "estimate")

    # ----------------------------------------------------------------------------------------- the switches
    def muted(self) -> bool:
        return self._hushed or bool((jload(self.file, {}) or {}).get("muted"))

    def mute(self, on: bool | None = None, by: str = "") -> str:
        """Mute (stop listening, stop speaking) or unmute; None flips it. by: "you" (/voice mute, the page): kept until
        you unmute, also over a restart. (0.15.0, a fix) Anyone else's (an add-on's, during a call, say) is held in
        memory only and never undoes yours: one left behind by a restart kept Voice muted for days. One that flips it
        FLAPS times within a minute isn't listened to for FLAP_REST_S: each flip closes the microphone."""
        on = (not self.muted()) if on is None else bool(on)
        if by == "you":
            data = jload(self.file, {}) or {}
            data["muted"], data["by"] = on, "you"
            jsave(self.file, data)
            self._hushed = self._hushed and on
        else:
            t = time.monotonic()
            if on:
                self._hushes.append(t)
                if t < self._hush_deaf or len(self._hushes) == FLAPS and t - self._hushes[0] < 60:
                    if t >= self._hush_deaf:
                        self._hush_deaf = t + FLAP_REST_S
                        self.app.events.emit("voice_mute_flapping", times=FLAPS)
                    self._hushed = False
                    return "Something keeps muting me every few seconds, so I'm not listening to it for now."
            self._hushed = on
        if on:
            self.speaker.stop()
            self.portal.close("muted")
            self._stop_listening("muted")
        self.app.events.emit("voice_mute", on=on, by=by or "add-on")
        return "Muted: not listening or speaking until /voice unmute." if on else "Unmuted."

    def _old_mute(self) -> None:
        """(0.15.0) A mute saved before 0.15.0 may be an add-on's, left behind by a restart (it looked like yours):
        asked about once, never undone by itself."""
        data = jload(self.file, {}) or {}
        if not data.get("muted") or data.get("by") or not self.setting("listen.on"):
            return
        data["by"] = "asked"
        jsave(self.file, data)
        self.app.notify(
            "My voice is muted, so I can't hear you at the desk. If that wasn't you, an add-on may have left it so.",
            kind="info",
            why="voice.muted",
            about="Voice is muted",
            buttons=[[("Unmute", "vrd:0:unmute"), ("Leave it", "vrd:0:leave")]],
        )

    def blocked(self) -> str:
        """Why it may not listen now ("" when it may)."""
        if self.voiceid.capturing:  # (voice id) enrolment or a test has the microphone
            return self.voiceid.capturing
        if not self.setting("listen.on"):
            return "listening is off"
        if self.muted():
            return "muted"
        if self.app.power.current == "paused":
            return "Kurooto is paused"
        if _sleeping(
            self.app
        ):  # (0.8.18, mind.sleep.senses_off) asleep: nothing listens until /wake, a message, a call
            return "Kurooto is asleep"
        if self.setting("listen.phone_away") and nearby.phone_out(self.app) is not None:  # (0.9.0) you're out
            return "your phone is out"
        if not self.app.power.may_run(self):
            return "on battery (saver mode)"
        if not self.setting("listen.calls") and self._on_call():
            return "you're on a call"
        if self.setting("listen.phone_call") and self._phone_busy():  # (0.9.0) the phone app is in another call
            return "you're on a phone call"
        if not self.setting("listen.night") and self._night():
            return "night hours"
        if self.parts.missing(  # (voice id) its own parts missing: every voice is unsure (fail closed), still heard
            [
                k
                for k in self.wants()
                if k not in {"pkg:wake", "pkg:voiceid"} and not k.startswith(("model:wake", "model:voiceid"))
            ]
        ):
            return "not set up yet"
        return ""

    def _phone_busy(self) -> bool:
        try:
            return self.app.availability.phone_busy_until() is not None
        except Exception:
            return False

    def _on_call(self) -> bool:
        from kurooto.web.tools_api import live_call

        try:
            return live_call(self.app)
        except Exception:
            return False

    def _night(self) -> bool:
        from kurooto.core.clock import now

        try:
            return self.app.availability.night(now()) is not None
        except Exception:
            return False

    # ------------------------------------------------------------------------------------------- hearing
    def gate(self) -> Gate:
        return Gate(
            [self.app.name, "Kurooto"],  # the name you gave it, and its own (the mishearings of both: names.py)
            judge=self._judge_kept if self.setting("listen.fast_live") else self.judge,
            threshold=float(self.setting("listen.threshold") or 0.7),
            close_s=float(self.setting("listen.close_s") or 8),
            after_speak_s=float(self.setting("listen.after_speak_s") or 6),
            use_model=bool(self.setting("listen.model_judge")),
            variants=list(self.setting("listen.name_variants") or []),
            veto=self.learner.veto if self.setting("listen.learn_nightly") else None,
        )

    def judge(self, prompt: str) -> str | None:
        """The model on this computer, and only there: Ollama at a loopback address, else the offline helper."""
        from kurooto import providers

        brain = providers.local(self.app)
        host = urllib.parse.urlparse(str(getattr(brain, "base_url", "") or "")).hostname if brain else None
        if brain is not None and host in LOOPBACK:
            r = brain.complete(prompt, effort="low", timeout=20)
            return r.text if r.ok else None
        helper = getattr(self.app, "helper", None)
        if helper is not None and helper.ready():
            return helper._generate(prompt, 40, 8)  # Ollama on this computer (core/helper.py)
        return None

    def judge_state(self) -> tuple[bool | None, str]:
        """(0.9.3, a fix) Whether judge() can answer: (True, "") yes; (False, why) a local model is set up but can't
        be used (the offline helper's speed test is for another model, or Ollama lacks it), so unclear speech, a
        look's statements among it, is dropped as chatter; (None, why) no model on this computer at all (the rules
        decide alone, as always without one); (None, "") listening or the model judge off."""
        if not self.setting("listen.on") or not self.setting("listen.model_judge"):
            return None, ""
        try:
            from kurooto import providers

            brain = providers.local(self.app)
        except Exception:
            brain = None
        host = urllib.parse.urlparse(str(getattr(brain, "base_url", "") or "")).hostname if brain else None
        if brain is not None and host in LOOPBACK:
            return True, ""
        helper = getattr(self.app, "helper", None)
        if helper is not None and helper.ready():
            return True, ""
        if helper is not None and helper.s("on"):
            tag = helper.model()["tag"]
            if not helper.tested():
                return False, f"the local judge can't run: the offline helper's {tag} hasn't passed its speed test here"
            return False, f"the local judge can't run: Ollama doesn't have {tag} or isn't running"
        return None, "no local judge (no model on this computer): unclear speech is left to the rules"

    def _judge_kept(self, prompt: str) -> str | None:
        """(0.9.2, voice.listen.fast_live) judge(), its answer kept JUDGED_S: the words judged at the first pause
        aren't judged again when the stretch ends (the seconds in the prompt's context aside)."""
        key = re.sub(r"\d+", "#", prompt)
        now = time.monotonic()
        with self._judged_lock:
            self._judged = {k: v for k, v in self._judged.items() if now - v[1] <= JUDGED_S}
            hit = self._judged.get(key)
            busy = self._judging.get(key)
            if hit is None and busy is None:
                busy = self._judging[key] = threading.Event()
                mine = True
            else:
                mine = False
        if hit is not None:
            return hit[0]
        if not mine:  # being judged right now (at the pause): its answer, not a second ask
            busy.wait(25)
            with self._judged_lock:
                hit = self._judged.get(key)
            return hit[0] if hit is not None else self.judge(prompt)
        try:
            out = self.judge(prompt)
            if out is not None:
                with self._judged_lock:
                    self._judged[key] = (out, time.monotonic())
            return out
        finally:
            with self._judged_lock:
                self._judging.pop(key, None)
            busy.set()

    def _early_text(self, pcm: bytes, flags: bytes) -> str | None:
        """(fast.Early, voice.listen.early) The words of a stretch so far, at a first pause; None when they wouldn't be
        written out in full anyway (Voice ID's gate: not your voice, no conversation open)."""
        vid = self.voiceid
        fast_live = bool(self.setting("listen.fast_live"))
        if vid.on() and ((vid.s("gate", True) and not self.portal.open) or fast_live):
            speech_s = sum(1 for f in flags if f) * 512 / 16000 if flags else len(pcm) / 32000
            who = vid.check(pcm, speech_s, adapt=False)
            self._early_who = who if fast_live else None  # (0.9.2, fast_live) hear() takes it, not a second check
            if fast_live and self._early_job is not None:
                self._early_job["who"] = who  # (0.15.0) at once: hear() may be here before the words are written out
                if self._early_job.get("by") == "live":  # Google's words are in: these only if they're needed (own())
                    return None
            if vid.s("gate", True) and not self.portal.open and who.decision != "owner":
                return None
        return self._write_out(pcm)

    # ------------------------------------------------------------------- 0.9.2: the fast way to Gemini Live
    def _fast_look(self, job: dict) -> None:
        """(voice.listen.fast_live, on Early's thread at the first pause) His face looked at the camera and his mouth
        moved during this stretch: Live's session is opened now (no sound: Live.prewarm), before the words are in."""
        if not self.setting("listen.fast_live") or not self.live.on():
            return
        try:
            since = (self._stretch_at or time.monotonic()) - FACE_BEFORE_S
            looking, talking = nearby.owner_attending(self.app, since)
            job["fast"] = bool(looking and talking)
            if job["fast"]:
                self.live.prewarm("fast", switch="listen.fast_live")
        except Exception as e:
            self.app.events.emit("voice_failed", part="fast live", error=f"{type(e).__name__}"[:100])

    def _fast_pause(self, job: dict, pcm: bytes, text: str | None) -> None:
        """(voice.listen.fast_live, after _fast_look and the words) The gate judges the words so far, so the local
        model's answer is ready (judge's cache) when the stretch ends. Nothing is sent here."""
        if not self.setting("listen.fast_live") or not self.live.on():
            return
        try:
            if text and text.strip():
                h = Heard(speech=True, text=text, seconds=len(pcm) / 32000)
                ctx = self.portal.context()
                self._moment(ctx, job.get("who"))
                self.gate().decide(h, ctx)  # its local model's answer is kept for hear() (judge)
        except Exception as e:
            self.app.events.emit("voice_failed", part="fast live", error=f"{type(e).__name__}"[:100])

    def _fast_early(self, audio: bytes, flags: bytes) -> dict | None:
        """(fast_live) The first pause's job when nothing more was said after it (its Voice ID verdict is reused)."""
        if not self.setting("listen.fast_live") or self.early is None:
            return None
        try:
            return self.early.peek(audio, flags)
        except Exception:
            return None

    def cue_quiet(self) -> bool:
        """(0.9.2) Sounds that only say "heard you" (Live's cue) are shown, not played, while the room wants quiet: a
        room mode of "night" or "silent" (Voice.room_mode, when a room-modes feature provides it)."""
        mode = getattr(self, "room_mode", None)
        try:
            return callable(mode) and str(mode() or "") in ("night", "silent")
        except Exception:
            return False

    def _write_out(self, pcm: bytes) -> str:
        t0 = loaded = time.monotonic()
        stt = None
        try:
            stt = self.stt()
            loaded = time.monotonic()
            return stt.text(pcm)
        except Exception as e:
            self.app.events.emit("voice_failed", part="writing out", error=f"{type(e).__name__}"[:100])
            return ""
        finally:  # (0.9.2, voice.listen.trace) the turn being heard on this thread: the wait and the work, in ms
            rec = self._rec
            if rec is not None and self._rec_tid == threading.get_ident():
                took = (time.monotonic() - t0) * 1000
                wait = (loaded - t0) * 1000 + float(getattr(stt, "last_wait", 0.0) or 0.0) * 1000
                rec["stt_runs"] += 1
                rec["stt_wait_ms"] += wait
                rec["stt_ms"] += max(0.0, took - wait)

    def hear(self, h: Heard, audio: bytes | None = None, flags: bytes = b"") -> str | None:
        """One stretch of sound, from the listener (or a test): written out here when it's speech, judged, and either
        dropped or taken through the portal. Returns Kurooto's reply when there was one.

        With Voice ID on, the voice is checked too (voiceid.py). With its gate (voice.speaker_id.gate) that comes
        first: someone else's voice that isn't calling Kurooto, with no conversation open, is dropped as chatter and
        never written out (only its first and last two seconds are, to hear the name). (0.9.2, a fix) A voice it's only
        unsure of is written out once in full instead (it was two passes, edges then all, the slowest turns), and
        dropped the same way when its name isn't said first or last. With conversation mode
        (voice.listen.conversation_mode) every stretch of speech is checked too, so another voice is noticed even with
        the gate off; with both off, only turns the gate calls addressed are checked.

        (0.9.2, voice.listen.trace) Each stretch leaves one numbers-only row in turn_log (trace.py)."""
        if self.blocked() or not self.app.is_on(self.id):
            return None
        turn = {"end": h.ended_at if h.ended_at is not None else time.monotonic()}  # (timing) from your last word
        rec = self.trace.new(turn["end"]) if self.setting("listen.trace") else None
        self._rec, self._rec_tid = rec, threading.get_ident()
        try:
            return self._hear(h, audio, flags, turn, rec)
        finally:
            self._rec = None
            if audio is not None:
                self.live.sooner.over(len(audio))  # (0.15.0) sent while you said it, and not taken: thrown away
            if rec is not None:
                if not rec["speech_s"]:
                    rec["speech_s"] = h.speech_s or (sum(1 for f in flags if f) * 512 / 16000 if flags else h.seconds)
                self.trace.done(rec, turn)

    def _verdict(self, audio: bytes, speech_s: float, voices=None, **kw):
        """(voice id) vid.check, timed into the turn's row (voiceid_ms, the word and the score: memory only)."""
        t0 = time.monotonic()
        who = self.voiceid.check(audio, speech_s, voices, **kw)
        rec = self._rec
        if rec is not None and self._rec_tid == threading.get_ident():
            rec["voiceid_ms"] += (time.monotonic() - t0) * 1000
            rec["id_verdict"], rec["id_score"] = who.decision, who.score
        return who

    def _hear(self, h: Heard, audio: bytes | None, flags: bytes, turn: dict, rec: dict | None) -> str | None:
        rec = rec if rec is not None else {}
        self.portal.close_s = float(self.setting("listen.close_s") or 8)
        self.portal.state("hearing")
        vid = self.voiceid
        on = vid.on()
        who = None
        if on:
            self.portal.mode = vid.mode()
            self.portal.tell_guests = bool(vid.s("tell_guests", True))
            if not h.speech_s:
                h.speech_s = sum(1 for f in flags if f) * 512 / 16000 if flags else h.seconds
        gate_first = bool(vid.s("gate", True))
        early = self._fast_early(audio, flags) if h.speech and audio is not None else None  # (fast_live)
        if on and (gate_first or self.setting("listen.conversation_mode")) and h.speech and audio is not None:
            if early is not None and early.get("who") is not None:  # (fast_live) checked at the pause already
                who = early["who"]
                rec["id_verdict"], rec["id_score"], rec["id_early"] = who.decision, who.score, 1
            else:
                who = self._verdict(audio, h.speech_s, h.voices)  # (voice id) who, before the words
            self._here(who)
        if h.wake and who is not None and who.decision == "owner":  # (0.9.2) his wake word in his voice
            self.live.prewarm("wake")
        if who is not None and on and (gate_first or self.setting("listen.conversation_mode")):
            # a look stood in for the owner's call, no one else's (0.8.18, look_anyone: for anyone's)
            closed = not self.portal.open or (self.portal.looked and not self.setting("listen.look_anyone"))
            if gate_first and who.decision != "owner" and not h.wake and closed:
                g = self.gate()
                edges = _edges(audio)
                if who.decision == "unsure" or edges is audio:  # (0.9.2, a fix) one pass, not edges then all
                    heard = self._write_out(audio)
                    if edges is audio or g.called(heard):
                        h.text = heard
                    heard = ""
                else:
                    heard = self._write_out(edges)
                    if not g.called(heard):
                        heard = ""  # dropped: someone else, not to it, never written out in full
                if not h.text and not heard:
                    self._heard_wave(audio)
                    del audio
                    self.heard[CHATTER] = self.heard.get(CHATTER, 0) + 1
                    self.portal.take(h, Decision(CHATTER, 0.9, "someone else, not to it"))
                    self.portal.state("listening", CHATTER)
                    rec.update(gate=CHATTER, rule="someone else, not to it", path="dropped")
                    return None
                heard = ""
        if h.speech and not h.text and audio is not None and self.early is not None:
            h.text = self.early.take(audio, flags) or ""  # (voice.listen.early) written out at the first pause
            if h.text:
                rec["early"] = 1
        if h.speech and not h.text and audio is not None:
            h.text = self._write_out(audio)
        fast.stamp(turn, "text")
        g = self.gate()
        ctx = self.portal.context()
        if on and self.setting("listen.conversation_mode"):  # (voice id) people talking: only its name opens it
            guests_here = who is not None and who.decision == "guest" and vid.others_lately() >= 3
            ctx.conversation = vid.conversation() or guests_here
            ctx.follow_s = float(self.setting("listen.conversation_follow_s") or 4)
        self._moment(ctx, who)
        self._count_voices(h, who)
        d = g.decide(h, ctx)
        if not d.addressed and d.why != TOLD_OFF and (own := self.early.own(audio)) and own != h.text:
            h.text = own  # (0.15.0, sooner.py) Google's words said no: those written out here get a say too
            d = g.decide(h, ctx)
        if d.why == TOLD_OFF:
            rec.update(gate="told off", rule=TOLD_OFF, path="told off")
            self._told_off(h, audio)
            return None
        d = self._timed_face_check(h, d, turn, who)
        rec.update(gate=d.klass, rule=d.why, face=self._face_word)
        self.heard[d.klass] = self.heard.get(d.klass, 0) + 1
        if not d.addressed:
            rec["path"] = "dropped"
            self._heard_wave(audio)
            del audio
            h.text = ""  # dropped here: never stored, logged or sent
            was_open = self.portal.open
            self.portal.take(h, d, who=who)
            if not was_open:
                self.portal.state("listening", d.klass)
            if d.klass == CHATTER and who is not None and who.decision == "owner":  # (0.16.8) the page can say why
                self.publish("voice_ignored", why="no face" if d.why in (NO_FACE, BLIND) else "not to it")
            if not self.portal.open:  # how that turn went stays unknown: not learned from
                self._pending = None
                vid.take_face()
            return None
        said = g.matcher.uncall(h.text) if h.wake or d.why == "its name" else h.text  # the call itself isn't sent
        if on and who is None and said and audio is not None:  # (voice id) the gate first is off: addressed only
            who = self._verdict(audio, h.speech_s, h.voices)
            self._here(who)
        if self._too_late(turn):  # (0.9.2, voice.listen.stage_deadline_s) never an answer half a minute late
            del audio
            rec["path"] = "lost"
            return self._lost(h, who)
        self.live.keep(audio, who)  # (voice.listen.live) an owner's admitted turn (anyone's: live_everyone), this turn
        del audio
        if on and who is None and said:  # nothing to check it with: unsure (fail closed)
            from kurooto.modules.voice.speakerid import UNSURE, Verdict

            who = Verdict(UNSURE, "no sound to check")
            rec["id_verdict"] = UNSURE
        if who is not None:
            self.publish("voice_state", state="addressed", portal=True, listening=True, why=d.why, who=who.word)
        self._went_well(who)
        if who is not None and who.decision == "owner" and not who.assisted:  # (0.9.0) sure by the voice alone
            self._face_learn()
        row = {**d.feats}
        if who is not None:  # checked after the decision: the row gets the verdict all the same
            row["speaker"], row["score"] = who.decision, who.score
        face = vid.take_face() if on else None
        reply = self._take(h, d, said, who, turn)
        rec["path"] = turn.get("path") or ("none" if who is not None and who.decision != "owner" and
                                           self.portal.mode == "owner_only_at_all" else "answered here")  # fmt: skip
        if self.portal.open:
            self._pending = {"row": row, "session": self.portal.session, "who": who.decision if who else "",
                             "face": face}  # fmt: skip
        return reply

    def _too_late(self, turn: dict) -> bool:
        limit = _num(self.setting("listen.stage_deadline_s"), 0.0)
        return limit > 0 and time.monotonic() - turn["end"] > limit

    def _lost(self, h: Heard, who) -> None:
        """(0.9.2, voice.listen.stage_deadline_s) Writing the words out and judging them took past the deadline (a busy
        machine): nothing is sent and no other AI takes the turn; it says LOST and stays open for the same voice."""
        ms = round((time.monotonic() - (h.ended_at or time.monotonic())) * 1000)
        h.text = ""
        self.lost_count += 1
        self.app.events.emit("voice_lost", ms=ms)
        self.portal.listen_on("lost you", who.decision if who is not None else "")
        self.publish("voice_text", who="kurooto", text=LOST)
        if self._speaks() and not self.portal_cut():
            self.speaker.say(LOST, wait=True)
        self.portal.last = self.portal.spoke_at = self.portal.clock()
        return None

    def gone(self) -> bool:
        """(0.9.0, voice.speak.stop_when_gone) Face presence says you've stepped away (its away state, never a turned
        head)."""
        if not self.setting("speak.stop_when_gone"):
            return False
        away = getattr(self.app, "away_from_desk", None)
        try:
            return bool(away is not None and away())
        except Exception:
            return False

    def hold_answer(self, text: str) -> None:
        """(0.9.0) An answer (or its unread rest) not read because you were away: kept in memory until Face's
        greeting offers it (face.greet.say "answers") and you say yes, or Kurooto stops."""
        text = (text or "").strip()
        if text:
            self.held_answers.append(text[:4000])
            self.app.events.emit("voice_answer_held", n=len(self.held_answers))

    def read_held(self, text: str) -> str | None:
        """(0.9.0) Right after the greeting offered held answers, a yes ("yes", "read it") is answered here: what was
        held, read in order (then cleared). None when it isn't that."""
        p = self.portal
        offered = p.open and p.opened_why == "greeting" and "say yes to hear" in p.last_reply
        if not self.held_answers or not offered or not READ_IT.match(text or ""):
            return None
        out = list(self.held_answers)
        self.held_answers.clear()
        head = "Here's what came while you were away." if len(out) > 1 else "Here it is."
        return " ".join([head, *out])

    def _count_voices(self, h: Heard, who) -> None:
        """(0.9.0, voice.listen.count_voices) Heard.voices, when nothing else filled it: 2 when Face presence saw two
        faces close and facing the camera in one frame of the stretch (core/nearby.py, counts only) and Voice ID called
        the voice someone else's (a guest). The owner's own voice never makes it two: his name or his look still open a
        talk. Without both, it stays unknown (None), as before."""
        if h.voices is not None or not self.setting("listen.count_voices") or who is None or who.decision != "guest":
            return
        end = h.ended_at if h.ended_at is not None else time.monotonic()
        try:
            most = nearby.facing_most(self.app, end - max(h.seconds, 0.0) - FACE_BEFORE_S, end + FACE_AFTER_S)
        except Exception:
            return
        if most >= 2:
            h.voices = 2

    def _here(self, who) -> None:
        """(0.9.0, presence.owner_here.voice) Voice ID called this voice yours, whatever it said and to whom: you're
        at the desk (core/here.py: the via only, never words)."""
        if who is not None and who.decision == "owner":
            here.owner_here(self.app, "voice")

    # ----------------------------------------------------------------------------- 0.8.13: the moment, told off
    def _moment(self, ctx: Context, who) -> None:
        """What the gate needs to know of the moment beyond the portal: the switches, Kurooto speaking, the faces in
        view (Face presence, core/nearby.py) and, with Voice ID, whose voice this is."""
        s = self.setting
        ctx.careful = bool(s("listen.careful_name"))
        ctx.chatter_s = float(s("listen.chatter_s") or 60)
        ctx.own_chatter = ctx.since_others_s is None or ctx.since_others_s > ctx.chatter_s
        ctx.own_voice = bool(s("listen.own_voice"))
        ctx.follow_window_s = float(s("listen.follow_s") or 0)
        ctx.told_off = bool(s("listen.told_off"))
        ctx.look_anyone = bool(s("listen.look_anyone"))
        ctx.look_company = bool(s("listen.look_in_company"))
        self.portal.follow_s = ctx.follow_window_s
        ctx.speaking = self.speaker.holding()
        if ctx.speaking:  # an output (a phone) may still be playing it: it hasn't finished speaking yet
            ctx.since_spoke_s = 0.0
        try:
            got = nearby.view(self.app)
        except Exception:
            got = None
        ctx.faces = got[0] if got is not None else None
        if who is not None:
            ctx.speaker, ctx.speaker_score = who.decision, who.score
            ctx.likely_owner = self._likely_owner(who, got)
            word = "owner" if ctx.likely_owner else who.decision  # (0.9.3) his unsure turn is still his
            p = self.portal
            if p.open and p.last_who:  # the voice it answered last, and that opened the talk
                had = {p.last_who, p.opener}
                ctx.same_speaker = had == {word}
                # (0.16.4, a fix) his voice, in a talk whose earlier turns it wasn't sure of: those may well have been
                # his. It was "another voice", so what he said next in his own talk was dropped
                if not ctx.same_speaker and word == "owner" and had <= {"owner", "unsure"}:
                    ctx.same_speaker = None

    def _likely_owner(self, who, view) -> bool:
        """(0.9.3, a fix) An "unsure" verdict whose score is at or above the guest line, with only his face or no face
        in view (Face presence looking, core/nearby.py; without a view it stays unsure) and nobody else noticed
        lately: his own voice through a microphone Voice ID knows less well (the phone's). It still can't act as his;
        it just isn't taken for a second voice."""
        if who is None or who.decision != "unsure" or not getattr(self.voiceid, "last_above", False):
            return False
        if view is None or not (view[0] == 0 or (view[0] == 1 and view[1])):  # Face presence must have looked
            return False
        try:
            from kurooto.core import biometric

            return not biometric.others_present(self.app)
        except Exception:
            return False

    # ------------------------------------------------------------------- need_face: only someone in front of it
    def _face(self):
        """Face presence, when need_face applies: the switch on, Face presence on and enrolled. Else None."""
        return self._face_on() if self.setting("listen.need_face") else None

    def _face_on(self):
        """Face presence on and enrolled, whatever Voice's switches say; else None."""
        if not self.app.is_on("face"):
            return None
        face = self.app.modules.get("face")
        try:
            return face if face is not None and face.enrolled() and not face.reenrol_needed() else None
        except Exception:
            return None

    def face_gate(self) -> tuple[str, str]:
        """("off", "") need_face doesn't apply (the voice rules as before); ("on", "") the camera may look;
        ("blind", why) Face presence is paused or the camera can't be used (why: its pause reason)."""
        face = self._face()
        if face is None:
            return "off", ""
        try:
            why = face.pause_reason()
        except Exception:
            why = "Face presence can't say"
        return ("blind", why) if why else ("on", "")

    def _face_seen_s(self) -> float | None:
        at = nearby.last_facing(self.app)
        return None if at is None else round(time.monotonic() - at, 1)

    def _fallback(self) -> str:
        how = str(self.setting("listen.need_face_fallback") or "voice").strip().lower()
        return "none" if how == "none" else "voice"

    def _voice_enough(self, d: Decision, who) -> bool:
        """(0.16.8, voice.listen.own_voice) The owner's voice, sure by the voice alone and with nobody else about, needs
        no face to call it by its name, to go on with a talk or to cut in. Anything vaguer (the local model's guess, a
        name that only sounds like it) still does."""
        if not self.setting("listen.own_voice") or who is None or who.decision != "owner" or who.assisted:
            return False
        if d.why not in VOICE_ENOUGH and not (d.why == "its name" and d.name in (EXACT, KNOWN)):
            return False
        ctx = self.portal.context()
        if ctx.since_others_s is not None and ctx.since_others_s <= float(self.setting("listen.chatter_s") or 60):
            return False
        try:
            seen = nearby.view(self.app)
        except Exception:
            seen = None
        return seen is None or seen[0] < 2

    def face_check(self, h: Heard, d: Decision, who=None) -> Decision:
        """An addressed turn stays addressed only when a face close to the camera and facing it was seen during the
        stretch or within FACE_AFTER_S of its end (core/nearby.py); else it's chatter. The wake word needs no face,
        and neither does the request right after it. When the camera can't see: need_face_fallback."""
        self._face_word = trace.FACE_UNCHECKED if not d.addressed else trace.FACE_FREE
        if not d.addressed or d.why in FACE_FREE:
            return d
        if d.why == "right after it was called" and self.portal.opened_why in FACE_FREE:
            return d
        if self._voice_enough(d, who):
            self._faced = True  # (voice.listen.live) as good as a face seen: his turns stay with Live
            return d
        state, _why = self.face_gate()
        self._face_word = trace.FACE_OFF if state == "off" else trace.FACE_BLIND
        if state == "off":
            return d
        if state == "on":
            end = h.ended_at if h.ended_at is not None else time.monotonic()
            lo, hi = end - max(float(h.seconds or 0), 0.0) - FACE_BEFORE_S, end + FACE_AFTER_S
            while True:
                looked, ok = nearby.facing(self.app, lo, hi)
                limit = hi
                if not looked:  # no frame in the stretch yet: a slow camera gets a little longer
                    limit = hi + FACE_SLOW_S
                    looked, ok = nearby.facing(self.app, lo, limit)
                if ok:
                    self._faced = True  # (voice.listen.live) a face was seen for this turn, not just let through
                    self._face_word = trace.FACE_SEEN
                    return d
                left = limit - time.monotonic()
                if left <= 0:
                    break
                self._face_sleep(min(0.1, left))
            if looked:
                self.face_counts["no_face"] += 1
                self._face_word = trace.FACE_NONE
                return self._not_to_it(d, NO_FACE)
        if self._fallback() == "voice":  # paused, busy, covered, or no frame came: the voice rules alone
            return d
        self.face_counts["blind"] += 1
        return self._not_to_it(d, BLIND)

    @staticmethod
    def _not_to_it(d: Decision, why: str) -> Decision:
        out = Decision(CHATTER, 0.9, why, d.name, d.where, d.careful)
        out.feats = dict(d.feats)
        return out

    def _face_hold(self) -> None:
        """(need_face, look_to_talk) While Voice listens, keep Face presence's camera looking (renewed); released
        otherwise. Without the hold the camera rests while you type, and a look would go unseen."""
        face = self._face() or (self._face_on() if self.setting("listen.look_to_talk") else None)
        listening = self.listener is not None and self.listener.running() and not self.blocked_why
        if face is None or not listening:
            self._face_release()
            return
        now = time.monotonic()
        if not self._face_hold_at or now - self._face_hold_at >= FACE_RENEW_S:
            try:
                held = face.hold_watch(FACE_HOLD, FACE_HOLD_S, core=True)
            except Exception:
                held = False
            self._face_hold_at = now if held else 0.0

    def _face_release(self) -> None:
        if not self._face_hold_at:
            return
        self._face_hold_at = 0.0
        face = self.app.modules.get("face")
        if face is not None:
            try:
                face.release_watch(FACE_HOLD)
            except Exception:
                pass

    # ------------------------------------------------------------------- look_to_talk: look at it to talk (0.8.17)
    def _look_why(self) -> str:
        """Why a look can't open the conversation now ("" when it can)."""
        if not self.setting("listen.look_to_talk"):
            return "off"
        if not self.app.is_on(self.id):
            return "Voice is off"
        why = self.blocked()  # listening off, muted, paused, a call, the night, not set up
        if why:
            return why
        if self._on_call():  # even with voice.listen.calls on: a look mustn't open a talk in the middle of a call
            return "you're on a call"
        if _asleep(self.app):
            return "Kurooto is asleep"
        if self._face_on() is None:
            return "Face presence is off or not enrolled"
        if self.listener is None or not self.listener.running():
            return "not listening"
        return ""

    def _look_by(self) -> tuple[str, str, dict]:
        """(0.8.17, look_gaze) What a look is judged by: ("eyes" | "head", the words for /voice, Face's gaze status)."""
        face = self.app.modules.get("face")
        try:
            g = face.gaze_status() if face is not None and self.app.is_on("face") else {}
        except Exception:
            g = {}
        if g.get("using") == "eyes":
            return "eyes", "by your eyes on the camera", g
        why = g.get("why") or "Face presence is off"
        return "head", f"by your head's turn: {why}", g

    def look_tick(self) -> None:
        """(look_to_talk) From Face presence each frame it looks at, and every second from background(): a steady look
        (look_dwell_s of frames with the owner looking at it, core/nearby.py; by his eyes, look_gaze_dwell_s: 0, the
        first such frame) opens the conversation (Portal.look);
        while it's open by a look and nothing was said yet, looking keeps it open and looking away for look_away_s
        closes it. One run of looks opens it once (or is spent when it finds it open already)."""
        p = self.portal
        if self.setting("listen.live_prewarm") and nearby.owner_looking_now(self.app) and not self._look_why():
            self.live.prewarm("face")  # (0.9.2) his recognised face looking at it: Live's connection opened ahead
        since, last = nearby.look(self.app)
        now = time.monotonic()
        now_looking = since is not None and last is not None and now - last <= LOOK_FRESH_S
        if p.open and p.looked:
            if now_looking:
                p.last = now  # close_s counts from when he looked away
            elif not p.busy and (last is None or now - last >= _num(self.setting("listen.look_away_s"), 3.0)):
                p.close("looked away")
            return
        dwell = _num(self.setting("listen.look_dwell_s"), 1.0)
        if self._look_by()[0] == "eyes":  # (0.8.17) eyes on the lens are a clear sign: at once, by default
            dwell = _num(self.setting("listen.look_gaze_dwell_s"), 0.0)
        if since is None or last is None or not now_looking or since == self._look_used or last - since < dwell:
            return
        if self._look_why():
            return
        self._look_used = since
        if p.look():
            self.look_count += 1

    def _face_learn(self) -> None:
        """(0.9.0, face.learn.from_voice) Voice ID was sure this turn was the owner's voice (not face-assisted, so the
        face isn't confirming itself): Face presence may learn from the frame of him it just saw."""
        face = self.app.modules.get("face")
        if face is None or not self.app.is_on("face"):
            return
        try:
            face.learn_from_voice()
        except Exception as e:
            self.app.events.emit("voice_failed", part="face learning", error=f"{type(e).__name__}"[:100])

    def tapped(self) -> tuple[bool, str]:
        """(0.9.0, voice.listen.tap_to_talk) For an add-on: a tap on its device (the Body face, while it isn't
        speaking: a tap while it speaks stays "stop") opens the conversation, silently (Portal.tapped). (True, "")
        or (False, why not): the switch off, Voice off, not listening, blocked (muted, a call, paused), asleep."""
        claimed = self._claim_tap()  # (0.9.2, voice.speaker_id.claim) "that was me", before opening a talk
        if claimed is not None:
            return claimed
        if not self.setting("listen.tap_to_talk"):
            return False, "off"
        if not self.app.is_on(self.id):
            return False, "Voice is off"
        why = self.blocked()
        if why:
            return False, why
        if self._on_call():
            return False, "you're on a call"
        if _asleep(self.app):
            return False, "Kurooto is asleep"
        if self.listener is None or not self.listener.running():
            return False, "not listening"
        return (True, "") if self.portal.tapped() else (False, "a conversation is open already")

    def _claim_tap(self) -> tuple[bool, str] | None:
        """(0.9.2) A tap within voice.speaker_id.claim_s of a "not sure" turn, with only the owner's face in view: that
        turn is heard again as his (VoiceID.claim), on the hearing thread, in a talk the tap opens. None: no claim here
        (the tap does what it did before)."""
        vid = self.voiceid
        if not vid.on() or not vid.s("claim", True) or not self.app.is_on(self.id) or self.blocked():
            return None
        if self.listener is None or not self.listener.running():
            return None
        ok, why, pcm, speech_s = vid.claim()
        if not ok or pcm is None:
            if why not in ("off", "nothing to claim"):
                self.app.events.emit("voiceid_claim_refused", why=why)
            return None
        self.portal.tapped()  # open (silently) if it isn't: the turn counts without the name
        flags = bytes([1]) * max(1, int(speech_s * 16000 / 512))
        self.publish("voice_state", state="claimed", portal=True, listening=True, why=CLAIM_WHY, who="you")
        self._heard_audio(pcm, False, len(pcm) / 32000, flags)
        return True, ""

    def _went_well(self, who) -> None:
        """An addressed turn in the same conversation, from the same voice: the turn before it went well (a row
        labelled 1), and a face-confirmed one may now refine the voice print (voiceid.learn_face)."""
        pend, self._pending = self._pending, None
        if pend is None or not self.portal.open or pend["session"] != self.portal.session:
            return
        if pend["who"] != (who.decision if who is not None else ""):
            return
        if self.setting("listen.learn_nightly"):
            try:
                self.learner.record(pend["row"], 1)
            except OSError as e:
                self.app.events.emit("voice_failed", part="learning", error=f"{type(e).__name__}"[:100])
        if pend["face"] is not None:
            self.voiceid.learn_face(pend["face"])

    def _told_off(self, h: Heard, audio: bytes | None) -> None:
        """Told off ("stop", "not you" ...) right after it opened or spoke: stop speaking at once, close the talk, no
        reply; a misfire event (the rules, never words) and, with learn_nightly, a training row labelled 0. (0.9.0) Over
        a line it said by itself (spoken_why), Calm and Brain's records note it (_mark_stop)."""
        just_spoke = self.speaker.holding() or time.monotonic() - self.speaker.until <= TOLD_SPOKE_S
        self.speaker.stop()
        self._heard_wave(audio)
        h.text = ""
        p = self.portal
        pend, self._pending = self._pending, None
        if pend is not None and pend["session"] != p.session:
            pend = None
        turn = pend["row"].get("rule") if pend is not None else ""
        self.misfires += 1
        self.heard[CHATTER] = self.heard.get(CHATTER, 0) + 1
        self.app.events.emit("voice_misfire", rule=(p.opened_why if p.open else "") or turn or "speaking", turn=turn)
        if pend is not None and self.setting("listen.learn_nightly"):
            try:
                self.learner.record(pend["row"], 0)
            except OSError as e:
                self.app.events.emit("voice_failed", part="learning", error=f"{type(e).__name__}"[:100])
        self.voiceid.take_face()  # a face-assisted turn that was told off is never learned from
        why, self.spoken_why = self.spoken_why, ""
        if why and just_spoke:  # over what it said by itself, not an answer to you
            self._mark_stop(why)
        if not p.close("told off"):
            p.state("listening", "told off")

    def _mark_stop(self, why: str) -> None:
        """(0.9.0, notify.calm.voice_stops) A "stop" over a line it said by itself: Calm notes it for that kind (it
        may offer to stop the kind after a few, never by itself), and Brain's records a "less" (mind/records.py)."""
        calm = getattr(self.app, "calm", None)
        if calm is None:
            return
        try:
            calm.voice_stop(why)
            if calm.s("voice_stops", True):
                from kurooto import mind
                from kurooto.mind import records

                did = records.decide(self.app, f"spoken:{why}"[:80], scored_reason=why)
                if did:
                    mind.connect(self.app).report("decision_outcome", {"decision": did, "result": "less"})
        except Exception as e:
            self.app.events.emit("voice_failed", part="told off", error=f"{type(e).__name__}"[:100])

    def _barge_who(self, pcm: bytes, speech_s: float, how: dict):
        """Voice ID's verdict on a cut-in, or None (Voice ID off): checked by the voice already -> the owner; else a
        check that never adapts (its own voice may be in it). One made early (_barge_early) travels in how["who"]."""
        if "who" in how:
            return how["who"]
        if not self.voiceid.on():
            return None
        from kurooto.modules.voice import barge as barge_mod
        from kurooto.modules.voice.speakerid import OWNER, Verdict

        if how.get("how") == barge_mod.VOICE:
            return Verdict(OWNER, barge_mod.OWN_WHY, how.get("score"), speech_s)
        return self.voiceid.check(pcm, speech_s, adapt=False, over_it=True)

    def _owner_cut(self, who) -> bool:
        """(0.9.4, voice.listen.barge_owner_stops) The cut-in is known to be the owner's voice: it never resumes."""
        return who is not None and who.decision == "owner" and bool(self.setting("listen.barge_owner_stops"))

    def _barge_ack(self) -> None:
        """(0.9.4) Stopped for the owner's words it couldn't make out: "Yes?" (speak.ack "word") or the tone ("tone"),
        once the speaker is free; off: silent."""
        how = str(self.setting("speak.ack") or "off").strip().lower()
        if how not in ("tone", "word") or not self._speaks() or self.portal_cut():
            return
        if self.listener is None or not self.listener.running():
            return

        def play() -> None:
            try:
                self._ack_sleep(fast.ACK_WAIT_S)
                got = self._ack_sound(how, fast.BARGE_ACK_WORD)
                if got is not None and not self.portal_cut():
                    self.speaker.ack(*got)
            except Exception as e:
                self.app.events.emit("voice_failed", part="acknowledgement", error=f"{type(e).__name__}"[:100])

        threading.Thread(target=play, name="voice-ack", daemon=True).start()

    def barge_turn(self, pcm: bytes, flags: bytes, how: dict, ended_at: float | None = None) -> str | None:
        """(barge.py) A stretch that talked over Kurooto; it has already stopped speaking. Written out here, then: a
        told-off phrase -> the told-off path (no reply); a question or a request -> it stops, and a new turn in the
        same conversation (the chat's context carries); anything else -> it carries on from the cut piece
        (Speaker.release, 0.8.17), the conversation open for voice.listen.follow_s. (0.9.4, barge_owner_stops) A
        cut-in known to be the owner's voice never carries on: anything else stops it ("stopped"), the conversation
        open for his next words, with "Yes?" or the tone per speak.ack. Returns the reply when there was one. An event
        with how and what came of it, never words."""
        if self.blocked() or not self.app.is_on(self.id):
            self.speaker.stop()
            return None
        seconds = len(pcm) / 32000
        speech_s = _speech_s(flags, seconds)
        h = Heard(speech=True, seconds=seconds, speech_s=speech_s, ended_at=ended_at)
        turn = {"end": ended_at if ended_at is not None else time.monotonic()}
        h.text = str(how["text"]) if "text" in how else self._write_out(pcm)  # (0.9.2) written out already
        fast.stamp(turn, "text")
        g = self.gate()
        self._pending = None  # the interrupted turn: how it went isn't known, nothing learned from it
        outcome = "listen"
        reply = None
        if self.setting("listen.told_off") and told_off(h.text, g.matcher):
            outcome = "told off"
            self._told_off(h, pcm)
        else:
            said = g.matcher.uncall(h.text).strip()
            who = self._barge_who(pcm, speech_s, how)
            if who is not None:
                self._here(who)
            mine = self._owner_cut(who)
            means = cut_in(said)  # (0.16.3) "no, what about Sunday" is a question; "wait" stops it, a guest's aside
            waits = means == "wait" and (who is None or who.decision != "guest")
            d = self._timed_face_check(h, Decision(ADDRESSED, 0.9, "barged in"), turn, who) if means == "asks" else None
            if d is not None and not d.addressed:  # (need_face) nobody in front of it: chatter, it carries on
                outcome = "no face"
                self.speaker.stop() if mine else self.speaker.release()
                self.heard[CHATTER] = self.heard.get(CHATTER, 0) + 1
                h.text = ""
                self.portal.take(h, d, who=who)
            elif d is not None:
                outcome = "turn"
                self.speaker.stop()  # the new turn is answered instead
                self.heard[ADDRESSED] = self.heard.get(ADDRESSED, 0) + 1
                if who is not None:
                    self.publish("voice_state", state="addressed", portal=True, listening=True, why="barged in",
                                 who=who.word)  # fmt: skip
                self.live.keep(pcm, who)
                reply = self._take(h, Decision(ADDRESSED, 0.9, "barged in"), said, who, turn)
            elif mine or waits:  # (0.9.4) his voice, words it can't make out (echo left in them): stopped, his next
                outcome = "stopped"  # words taken
                self.speaker.stop()
                h.text = ""
                self.portal.listen_on("barged in", who.decision if who is not None else "")
                self._barge_ack()
            else:  # not "stop", not a question or a request ("mm", a cough): it says the cut sentence again, on
                outcome = "resumed" if self.speaker.held() else "listen"
                self.speaker.release()
                h.text = ""  # not sent: dropped here
                self.portal.listen_on("barged in", who.decision if who is not None else "")
        del pcm
        self.app.events.emit("voice_barge", how=how.get("how", ""), outcome=outcome)
        return reply

    def learn_nightly(self, payload=None) -> dict | None:
        """The nightly fit (learn.py), on a thread of its own: numbers only into the event."""
        if not self.setting("listen.learn_nightly"):
            return None
        out = self.learner.train()
        self.app.events.emit(
            "voice_learned", rows=out["rows"], good=out["good"], misfires=out["misfires"], active=out["active"]
        )
        return out

    def ask_brain(self, text: str, who=None) -> str:
        """An addressed turn to your AI, like a chat message (spoken style); its answer as text. who: Voice ID's
        verdict, which travels with the message (Incoming.speaker); not the owner's goes to core/guest.py.

        0.8.16 (fast.py): a soft sound says it heard you while the AI thinks (voice.speak.ack); your own turns are
        spoken as the AI writes them when it can stream (voice.speak.stream) and plain chat may go to a quicker AI
        (voice.listen.fast_brain), both through the queue's turn_options (core/jobs.py); the turn's times are kept."""
        turn = self._turn_t if self._turn_t is not None else {"end": time.monotonic()}
        self.spoken_why = ""  # (0.9.0) what's said next answers a turn: a stop over it isn't about a kind of line
        room = self.room.heard(text, who)  # (0.9.2) "night mode", "go silent": his verified turn only
        if room is not None:
            return room
        if who is None or who.decision == "owner":  # (0.9.0) "yes" to the greeting's offer of held answers
            held = self.read_held(text)
            if held is not None:
                return held
            self._take_checkin_offer(text)  # (0.9.1) "yes" to the waited check-in: this turn starts it, here
        path = trace.route(self._route_facts(who, turn))  # (0.9.2) which way: trace.py, its table tests
        word = who.decision if who is not None else ""
        turn["path"] = path
        if path == trace.LIVE:  # (voice.listen.live) Gemini Live answers it aloud, or None
            said = self.live.turn(text, turn)
            if said is not None:
                self._talk_line("you", text)  # (after_talk) a Live turn is a turn of this talk too
                self._talk_line(self.app.name, said)
                self._desk_chat(text, said, "live")
                return said
        elif path == trace.LIVE_GUEST:  # (0.9.2, voice.listen.live_everyone) anyone else's turn: Live's guest session
            said = self.live.turn(text, turn, guest=word or "none")
            if said is not None:  # never his history, Brain or the talk's lines; kept as a guest's turn (memory)
                if said and who is not None and self.voiceid.on():
                    self.voiceid.heard_guest(text, said)
                return said
        turn["path"] = trace.fallback(path, word)
        replies: list[str] = []
        msg = Incoming(
            text=self.desk_call_line(text) if who is None or who.decision == "owner" else text,
            via="voice",
            voice=True,
            respond=lambda t, buttons=None: replies.append(str(t)),
            speaker=who.decision if who is not None else "",
            speaker_by="voice" if who is not None else "",
            timing={},
        )
        self._ack(turn)
        if who is not None and who.decision != "owner":  # (voice id) a guest's turn: kept in memory for this talk only
            self.app.handle(msg)
            fast.stamp(turn, "sent")
            gid = getattr(msg, "job", None)
            try:
                answer = self._wait_job(msg) if gid else "\n".join(replies)
            finally:
                if gid:  # its words leave the request list once answered (or given up on)
                    try:
                        self.app.jobs.forget_guest(gid)
                    except Exception as e:
                        self.app.events.emit("voice_failed", part="guest words", error=f"{type(e).__name__}"[:100])
            fast.stamp(turn, "first_text")
            fast.stamp(turn, "answer")
            if answer:
                self.voiceid.heard_guest(text, answer)  # without the greeting: the next turn's AI never sees the name
                answer = f"{self._greet_guest()}{answer}"
            return answer
        self._talk_line("you", text)  # (0.9.0, after_talk) your turn (not a guest's: those returned above)
        stream, opts = self._turn_opts(text, turn)
        options = getattr(self.app.jobs, "turn_options", None)
        fast.stamp(turn, "taken")
        if options is not None and opts:
            with options(**opts) as got:
                self.app.handle(msg)
        else:
            self.app.handle(msg)
            got = {}
        for step, at in (msg.timing or {}).items():  # (0.8.17) where the routing spent its time
            fast.stamp(turn, step, at)
        fast.stamp(turn, "sent")
        jid = getattr(msg, "job", None)
        if stream is not None and (not jid or got.get("jid") != jid):  # answered here, or not the request it waits on
            stream.cancel()
            stream = None
        self._stream = stream
        if not jid:
            fast.stamp(turn, "first_text")
            fast.stamp(turn, "answer")
            self._talk_line(self.app.name, "\n".join(replies))
            self._desk_chat(text, "\n".join(replies))
            return "\n".join(replies)
        answer = self._wait_job(msg) if stream is None else self._wait_job(msg, stream)
        if stream is not None and stream.cut and not answer:  # cut off mid-answer: what it said is the answer shown
            answer = "".join(stream.raw).strip()
        turn["streamed"] = 1 if stream is not None and stream.raw else 0
        fast.stamp(turn, "first_text")
        fast.stamp(turn, "answer")
        self._talk_line(self.app.name, answer)
        self._desk_chat(text, answer)
        chat = self.app.modules.get("chat")
        if chat is not None and answer and chat.owns(jid):  # the conversation goes on, as a typed one does
            try:
                chat.record_turn(self.app.jobs.get(jid).prompt, answer)
            except Exception:
                pass
        return answer

    def _route_facts(self, who, turn: dict) -> dict:
        """(0.9.2) The facts trace.route() picks a turn's way by."""
        from kurooto.core import guest

        return {
            "who": who.decision if who is not None else "",
            "live": self.live.on(),
            "everyone": self.live.everyone(),
            "faced": bool(turn.get("faced")),
            "kept": self.live._pcm is not None,
            "speak": bool(self.setting("speak.on")),
            "cut": self.portal_cut(),
            "at_all": guest.setting(self.app, "mode", "owner_only_acts") == "owner_only_at_all",
        }

    def _turn_opts(self, text: str, turn: dict) -> tuple[fast.Stream | None, dict]:
        """(0.8.16) What your own turn's request gets (core/jobs.py turn_options): the stream that speaks its answer
        as it's written (voice.speak.stream), the AI for plain chat (voice.listen.fast_brain), and the time the AI
        starts on it."""
        opts: dict = {"on_start": lambda brain: fast.stamp(turn, "start")}
        stream = None
        if self.setting("speak.stream") and self._speaks() and not self.portal_cut():
            stream = fast.Stream(self.speaker, turn, wait_s=JOB_WAIT_S)
            opts["on_text"] = stream.feed
        pick = self._fast_choice(text)
        if pick is not None:
            turn["fast"], turn["pick"] = 1, pick[0]
            opts.update(pick[1])
        return stream, opts

    def _fast_choice(self, text: str) -> tuple[str, dict] | None:
        """(voice.listen.fast_brain) (key, request options) for plain chat that needs nothing of yours and no tools
        (fast.chat_only), or None: your AI as before."""
        how = str(self.setting("listen.fast_brain") or "same").strip().lower()
        if how not in FAST_BRAINS or how == "same" or not fast.chat_only(self.app, text):
            return None
        if how == "local":
            from kurooto import providers

            try:
                local = providers.local(self.app)
            except Exception:
                local = None
            return (local.id, {"brain": local.id, "text_only": True, "effort": "low"}) if local is not None else None
        try:
            return self.fastpick.pick(self.app)
        except Exception:
            return None

    def _speaks(self) -> bool:
        """Will its answers be spoken (the switches only: nothing is loaded)?"""
        return bool(self.setting("speak.on")) and (self.setting("speak.engine") or "kokoro") in ("kokoro", "piper")

    # ------------------------------------------------------------------------------------- 0.8.16: speed
    def _timed_face_check(self, h: Heard, d: Decision, turn: dict, who=None) -> Decision:
        """face_check, with how long it took (it waits for a frame only when none that counts was seen yet)."""
        t0 = time.monotonic()
        self._faced = False
        out = self.face_check(h, d, who)
        if self._faced and out.addressed:
            turn["faced"] = 1  # (voice.listen.live) only such a turn may go to Live
        if d.addressed:
            turn["face_ms"] = round((time.monotonic() - t0) * 1000)
        fast.stamp(turn, "gate")
        return out

    def _take(self, h: Heard, d: Decision, said: str, who, turn: dict) -> str | None:
        """portal.take for a turn it answers, its times kept while it's heard, sent and spoken."""
        self._turn_t = turn
        try:
            return self.portal.take(h, d, text=said, who=who)
        finally:
            self._turn_t = None
            self.live.keep(None)
            st, self._stream = self._stream, None
            if st is not None:  # never finished (the portal spoke something else): nothing more of it is said
                st.cancel()
            self._timed(turn)

    def _timed(self, turn: dict) -> None:
        """(voice.listen.timing) A turn that went to the AI: its times, as numbers only, into the event log and the
        medians; and how quickly a quicker AI answered (fast_brain fastest)."""
        if "sent" not in turn:
            return
        if turn.get("pick") and "first_text" in turn:
            self.fastpick.note(turn["pick"], turn["first_text"] - turn["sent"])
        if not self.setting("listen.timing"):
            return
        row = fast.numbers(turn)
        self.timings.append(row)
        self.app.events.emit("voice_timing", **row)

    def speed(self) -> dict:
        """The medians of the last turns' times (ms from your last word), and how many turns; (0.9.2) p50 and p90 of
        the ones that matter ("p50_p90": {stamp: [p50, p90]})."""
        return {"on": bool(self.setting("listen.timing")), **fast.medians(self.timings),
                "p50_p90": fast.spread(self.timings)}  # fmt: skip

    @property
    def turn_log(self) -> list[dict]:
        """(0.9.2, voice.listen.trace) The last turns heard (at most trace.KEEP), newest last, one dict each, numbers
        and set words only: seq, at, gate ("addressed", "chatter", "noise", "told off"), rule, face ("seen", "none",
        "blind", "off", "free", "" not checked), id_verdict ("owner", "unsure", "guest", "" with Voice ID off),
        id_score (or None), path ("live", "live_guest", "brain", "guest", "dropped", "lost", ...), speech_s, the stage
        times in ms from the last word (voiceid_ms, stt_wait_ms, stt_ms, text_ms, gate_ms, sent_ms, audio_ms, play_ms
        ...), stt_runs, load. For add-ons on this computer (the Body's one-word verdict): never sent anywhere."""
        return [dict(r) for r in self.trace.rows]

    def _ack(self, turn: dict) -> None:
        """(voice.speak.ack) The moment a turn goes to the AI: a soft sound after ACK_WAIT_S, unless the answer is
        already arriving by then or something is being said. Only for a turn heard through the microphone."""
        how = str(self.setting("speak.ack") or "off").strip().lower()
        if how not in ("tone", "word") or not self._speaks() or self.portal_cut():
            return
        if self.listener is None or not self.listener.running():
            return
        threading.Thread(target=self._ack_play, args=(how, turn), name="voice-ack", daemon=True).start()

    def _ack_play(self, how: str, turn: dict) -> None:
        try:
            self._ack_sleep(fast.ACK_WAIT_S)
            if "first_text" in turn or "answer" in turn or self.speaker.holding() or self.portal_cut():
                return
            got = self._ack_sound(how)
            if got is not None:
                self.speaker.ack(*got, turn)
        except Exception as e:
            self.app.events.emit("voice_failed", part="acknowledgement", error=f"{type(e).__name__}"[:100])

    def _ack_sound(self, how: str, word: str = fast.ACK_WORD) -> tuple[bytes, int] | None:
        """The tone (made here), or the word as this voice says it (made once per voice and speed, kept in memory);
        the tone when the voice can't. word: (0.9.4) barge_owner_stops says "Yes?" instead of "Hmm."."""
        if how == "word":
            tts, _why = self.tts()
            if tts is not None:
                key = ("word", *self.tts_key()) if word == fast.ACK_WORD else ("word", word, *self.tts_key())
                if key not in self._ack_sounds:
                    try:
                        self._ack_sounds[key] = tts.synth(word)
                    except Exception:
                        self._ack_sounds[key] = None
                if self._ack_sounds[key] is not None:
                    return self._ack_sounds[key]
        if "tone" not in self._ack_sounds:
            self._ack_sounds["tone"] = (fast.tone(fast.ACK_RATE), fast.ACK_RATE)
        return self._ack_sounds["tone"]

    def _warm(self) -> None:
        """(warm_up, warm_brain) When listening starts: the transcriber warmed on the hearing thread (half a second of
        silence written out), the voice on a thread of its own (a word made, never played), and the AI's program."""
        if self.setting("listen.warm_up"):
            try:
                self._work.put_nowait(WARM)
            except queue.Full:
                pass
            if self._speaks():
                threading.Thread(target=self._warm_voice, name="voice-warm", daemon=True).start()
        if self.setting("listen.warm_brain") and time.monotonic() - self._brain_warm_at > WARM_BRAIN_S:
            self._brain_warm_at = time.monotonic()
            threading.Thread(target=self._warm_brain, name="voice-warm-brain", daemon=True).start()

    def _warm_stt(self) -> None:
        try:
            stt = self.stt()
            key = ("stt", *self._stt_key)
            if key in self._warmed:
                return
            t0 = time.monotonic()
            stt.text(bytes(16000))
            self._warmed.add(key)
            self.app.events.emit("voice_warm", part="transcriber", ms=round((time.monotonic() - t0) * 1000))
        except Exception as e:
            self.app.events.emit("voice_failed", part="warming", error=f"{type(e).__name__}"[:100])

    def _warm_voice(self) -> None:
        t0 = time.monotonic()
        tts, _why = self.tts()
        if tts is None:
            return
        tts = getattr(tts, "here", tts)  # (0.16.9) the one here is what needs warming: nothing is sent for it
        key = ("tts", *self._tts_key)
        if key in self._warmed or not self.speaker.lock.acquire(timeout=5):
            return
        try:
            tts.synth("Okay.")
            if str(self.setting("speak.ack") or "") == "word":
                self._ack_sound("word")
            self._warmed.add(key)
            self.app.events.emit("voice_warm", part="voice", ms=round((time.monotonic() - t0) * 1000))
        except Exception as e:
            self.app.events.emit("voice_failed", part="warming", error=f"{type(e).__name__}"[:100])
        finally:
            self.speaker.lock.release()

    def _warm_brain(self) -> None:
        """With fast_brain local, the model on this computer answers a word (it loads now, not on your first turn);
        with Claude Code as your AI, its program is run once for its version (its files are read from disk now, not
        on your first turn). Nothing leaves the computer."""
        from kurooto import providers

        t0 = time.monotonic()
        try:
            if str(self.setting("listen.fast_brain") or "") == "local":
                local = providers.local(self.app)
                if local is not None:
                    local.complete("Say OK.", effort="low", timeout=60)
                    part = "local model"
                else:
                    return
            else:
                main = providers.build(self.app, str(self.app.settings.get("brain.main") or ""))
                from kurooto.providers.claude import ClaudeCode

                if not isinstance(main, ClaudeCode) or not main.exe:
                    return
                from kurooto.core import proc

                base = list(main.exe) if isinstance(main.exe, list) else [main.exe]
                proc.run([*base, "--version"], timeout=30, env=main.env())
                part = "brain"
        except Exception as e:
            self.app.events.emit("voice_failed", part="warming", error=f"{type(e).__name__}"[:100])
            return
        self.app.events.emit("voice_warm", part=part, ms=round((time.monotonic() - t0) * 1000))

    def _wait_job(self, msg: Incoming, stream: fast.Stream | None = None) -> str:
        jid = msg.job
        done = self._jobs.setdefault(jid, threading.Event())
        try:
            end = time.monotonic() + JOB_WAIT_S
            while time.monotonic() < end:
                j = self.app.jobs.get(jid)
                if j is None or j.status in ("ok", "failed") or self.portal_cut():
                    break
                if stream is not None and stream.cut:  # (stream) stopped or cut in on while it was still being written
                    break
                done.wait(0.5)
            j = self.app.jobs.get(jid)
        finally:
            self._jobs.pop(jid, None)
        if j is None or j.status != "ok":
            return "I couldn't get an answer just now." if j is not None and j.status == "failed" else ""
        return (j.result or "").strip()

    def _portal_speak(self, text: str) -> None:
        """The portal's reply, aloud: not when muted or turned off meanwhile (the text is on the dashboard). An answer
        that was being spoken as it was written (voice.speak.stream) is finished: only what wasn't said yet."""
        st, self._stream = self._stream, None
        if self.live.spoken():  # (voice.listen.live) Gemini Live said it already
            return
        if self.portal_cut():
            if st is not None:
                st.cancel()
            return
        if st is not None:
            st.finish(text)
            return
        self.speaker.turn = self._turn_t
        self.spoken_why = ""  # (0.9.0) an answer to you: being told off over it isn't about a kind of message
        self.speaker.say(text, wait=True)

    def portal_cut(self) -> bool:
        return not self.app.is_on(self.id) or self.muted()

    def _job_done(self, job, result, info) -> None:
        ev = self._jobs.get(job.id)
        if ev is not None:
            ev.set()
            return
        readable = (
            self.app.is_on(self.id)
            and self.setting("speak.what") == "all"
            and not self.muted()
            and getattr(job, "lane", "you") == "you"
            and not job.quiet
            and not getattr(job, "background", False)
            and getattr(result, "ok", False)
            and getattr(result, "text", "")
        )
        away = getattr(self.app, "away_from_desk", None)
        if away is not None and self.app.settings.get("face.away.hold_desktop") and away():
            if readable:  # (0.9.0) offered when you're back (face.greet.say "answers")
                self.hold_answer(result.text)
            return  # stepped away from the desk (Face presence): the answer stays on screen, not read to an empty room
        if not readable:
            return
        if (
            self.setting("speak.guests_private")
            and getattr(result, "ok", False)
            and getattr(result, "text", "")
            and self.app.notifier.guests_here()
        ):  # (0.9.0) someone else is here: on screen, with a button to read it aloud
            self._unread = str(result.text)
            self.app.notify(
                "Not read aloud: someone else is here. The answer is on screen.",
                kind="info",
                why="asked",
                buttons=[[("Read it aloud", "vrd:0:read")]],
            )
            return
        # (0.9.0, a fix) read without being asked for aloud (Telegram, the app): Calm's rules for spoken words apply,
        # never counted against the daily limit (core/calm.py, voice.read_all); answers to what you say aloud and the
        # talk box are never this path (their requests are quiet or waited on above)
        calm = getattr(self.app, "calm", None)
        if calm is not None and not calm.speak_ok("voice.read_all"):
            return
        self.spoken_why = "voice.read_all"
        self.speaker.say(result.text, wait=False)

    def add_output(self, fn: Output) -> Callable[[], None]:
        """Play Kurooto's voice elsewhere (an add-on: another device). fn(pcm, sr, stop) gets each piece's 16-bit
        mono PCM at the engine's own rate `sr` (a sentence, or short ones joined), newest output first, instead of
        this computer's speakers; it blocks until the sound has played (or `stop` is set: /voice stop, mute, Voice
        off) and returns True, or False when it can't now (the next output,
        finally the speakers, play it). Raising counts as False (voice_failed part="output", once). It runs on the
        speaking thread while holding() is true, so the microphone doesn't hear Kurooto. Returns remove().

        (0.9.2) Gapless, optional: an output whose fn has an attribute `ahead_s` (seconds, > 0) is handed the next
        piece that long before the piece playing ends, so it can start it at that one's end time (Web Audio: start()
        at the previous buffer's end) instead of fetching it after it. Each call still blocks until its own piece has
        played (on a thread of Voice's), must not stop the piece playing when a new one comes, and gets its own
        `stop`; a stop or barge-in sets every one handed over. Speech isn't over (the microphone is held) until all
        have played. Without the attribute, nothing changes: one piece at a time."""
        return self.speaker.add_output(fn)

    def _unasked_rate(self) -> float | None:
        """(Brain 0.8.14, mind.register) the pace for what it says unasked: voice.speak.rate within +-8% by its
        register; None (the setting as it is) when Brain or the register is off."""
        base = float(self.setting("speak.rate") or 1.0)
        try:
            from kurooto.mind import register

            r = register.rate(self.app, base, unprompted=True)
        except Exception:
            return None
        return r if r != base else None

    def say(self, text: str, wait: bool = False, unprompted: bool = False, why: str = "") -> tuple[bool, str]:
        """Speak this now (POST /api/voice/say, /voice say). unprompted: an add-on's line said without being asked
        (Brain's register sets its pace; 0.9.0: it's also mirrored into Chat, and `why`, its Calm reason, is what a
        "stop" over it marks); anything said back to you keeps voice.speak.rate."""
        if not self.app.is_on(self.id):
            return False, "Voice is off."
        if self.muted():
            return False, "Voice is muted (/voice unmute)."
        text = (text or "").strip()[:4000]
        if not text:
            return False, "Nothing to say."
        self.publish("voice_text", who="kurooto", text=text)
        self.spoken_why = (why or "voice.unprompted") if unprompted else ""
        if unprompted:
            self.mirror(text)
        return self.speaker.say(text, wait=wait, rate=self._unasked_rate() if unprompted else None)

    def greet(self, text: str, listen_s: float, talk: bool = True) -> tuple[bool, str]:
        """Face presence's greeting (0.8.10): shown, spoken (waiting for it to finish), then, when `talk` and listening
        is on and not blocked, the conversation opens for listen_s seconds (Portal.invite). (False, why) when it can't
        speak; (True, "talk") when the conversation opened; (True, why not) when only spoken. Never sent anywhere."""
        if not self.app.is_on(self.id):
            return False, "Voice is off"
        if self.muted():
            return False, "Voice is muted"
        if _drowsing(self.app):  # (Brain, 0.8.14) asleep or nearly: nothing is said aloud by itself (mind/sleep.py)
            return False, "Kurooto is asleep"
        tts, why = self.tts()
        if tts is None:
            return False, why or "Voice can't speak"
        self.publish("voice_text", who="kurooto", text=text)
        self.spoken_why = "face.greet"
        self.mirror(text)
        ok, why = self.speaker.say(text, wait=True, rate=self._unasked_rate())  # a greeting is said unasked
        if not ok:
            return False, why
        if not talk:
            return True, "spoken"
        blocked = self.blocked()
        if blocked:
            return True, f"spoken; not listening: {blocked}"
        self.portal.invite(text, listen_s)
        return True, "talk"

    # ------------------------------------------------------------- the shared spoken answer (0.9.1, L41)
    def others_here(self) -> bool:
        """Someone besides you is at the desk (core/biometric.py, or the notifier's faces-and-voices check): nothing
        of yours is said aloud then and no spoken answer is taken (R10)."""
        from kurooto.core import biometric

        try:
            if biometric.others_present(self.app):
                return True
        except Exception:
            pass
        guests = getattr(self.app.notifier, "guests_here", None)
        try:
            return bool(guests()) if guests is not None else False
        except Exception:
            return False

    def verdict_of(self, emb: list[float] | None, speech_s: float) -> str:
        """Voice ID's word for one stretch's numbers: "owner", "unsure" or "guest"; "" with Voice ID off. The score
        never leaves here."""
        if not self.voiceid.on():
            return ""
        from kurooto.modules.voice import speakerid as sid

        try:
            t = self.voiceid.template() if not self.voiceid.problem() else None
            if t is None or not emb:
                return sid.UNSURE
            score = sid.dot(list(emb), sid.from_b64(t["centroid"]))
            ctx = sid.Ctx(now=self.portal.clock(), face_owner=self.voiceid.face_owner())
            return sid.decide(score, self.voiceid.thresholds(t), speech_s, ctx, **self.voiceid.rules()).decision
        except Exception:
            return sid.UNSURE

    def spoken_answer(self, prompt: str = "", timeout_s: float = SPOKEN_WAIT_S, why: str = "") -> dict | None:
        """(0.9.1, L41) The shared spoken answer, for Kurooto's own features and add-ons (an add-on's yes or no can call
        this or spoken_yes instead of keeping its own): says `prompt` (unprompted, `why` its Calm reason), then takes
        the next stretch of speech through listen_once (whatever voice.addons.listen says). {"text", "who"}: who is
        Voice ID's word ("owner", "unsure", "guest"; "" with Voice ID off); a caller that acts on the answer needs
        "owner" (R8). None: Voice off or muted, someone else here (R10), it couldn't speak, or nothing was said in
        time. The sound is never kept; the text goes only to the caller."""
        if not self.app.is_on(self.id) or self.muted() or self.others_here():
            return None
        if prompt:
            ok, _ = self.say(prompt, wait=True, unprompted=True, why=why or "voice.unprompted")
            if not ok:
                return None
        got = self.listen_once(timeout_s, own=True)
        if not got or not str(got[0] or "").strip():
            return None
        text, emb, secs = got
        who = self.verdict_of(emb, float(secs or 0))
        self.app.events.emit("voice_spoken_answer", who=who or "unchecked")
        return {"text": str(text).strip(), "who": who}

    def spoken_yes(self, prompt: str, timeout_s: float = SPOKEN_WAIT_S, why: str = "", need_owner: bool = True):
        """(0.9.1) A yes or no said aloud: True, False, or None (no clear answer, not your voice, or none). need_owner
        False also takes an answer with Voice ID off (for a question that changes nothing)."""
        got = self.spoken_answer(prompt, timeout_s, why)
        if got is None or (got["who"] != "owner" and (need_owner or got["who"] != "")):
            return None
        said = got["text"].strip().strip(".!")
        return True if SAID_YES.match(said) else False if SAID_NO.match(said) else None

    # ---------------------------------------------------------- messages said aloud at the desk (0.9.1, L42)
    def spoken_message(self, msg) -> bool:
        """(voice.speak.messages; the notifier's on_deliver) A due reminder or an ask-me question that just went out
        everywhere as usual is also said aloud, when Face presence has you at the desk, alone, and Calm's rules allow
        it. Never an approval. On its own thread; True when it started."""
        if not self.setting("speak.messages") or not self.app.is_on(self.id) or self.muted():
            return False
        kind = str(getattr(msg, "kind", "") or "")
        if kind not in ("reminder", "question") or (kind == "question" and getattr(msg, "map_kind", "") != "ask"):
            return False
        if kind == "question":
            q = self.app.ask.get(str(msg.map_ref or ""))
            if not q or q.get("kind") != "question":
                return False  # an approval waits for your tap (R8)
        n = self.app.notifier
        if not n.at_desk() or self.others_here():
            return False
        why = f"voice.messages.{kind}"
        calm = getattr(self.app, "calm", None)
        if calm is not None and not calm.speak_ok(why, about=str(getattr(msg, "about", "") or "")):
            return False
        threading.Thread(target=self._say_message, args=(msg, why), name="voice-message", daemon=True).start()
        return True

    def _say_message(self, msg, why: str) -> None:
        try:
            from kurooto.core.ask import OPEN

            if msg.kind == "question":
                q = self.app.ask.get(str(msg.map_ref or ""))
                if not q or q.get("status") not in OPEN:
                    return
                got = self.spoken_answer(f"A question for you: {q['text']}", why=why)
                if got and got["who"] == "owner":  # your voice: it's answered, and taken down everywhere
                    r = self.app.ask.answer(q["id"], got["text"], via="voice")
                    self.say("Noted." if r.get("ok") else "That one was dealt with already.", wait=False)
                    self.app.events.emit("voice_message_answered", kind="question", ok=bool(r.get("ok")))
                return
            text = " ".join(str(msg.text or "").split("\n\n")[0].split())
            got = self.spoken_answer(f"Reminder: {text}"[:600], why=why)
            if got and got["who"] == "owner" and SAID_DONE.match(got["text"].strip()) and msg.map_kind:
                self.app.notifier.retract(msg.map_kind, msg.map_ref)  # heard: its copies come down
                self.app.events.emit("voice_message_answered", kind="reminder", ok=True)
        except Exception as e:
            self.app.events.emit("voice_failed", part="message aloud", error=f"{type(e).__name__}"[:100])

    # --------------------------------------------------------------- a call taken at the desk (0.9.1, L34)
    def desk_call(self, since: str, reason: str, script: str) -> bool:
        """(calls.desk_first) You said yes to taking a call here: the conversation opens with its first words, and
        until it closes each of your turns goes to your AI with the call's steps (Live, if voice.listen.live is on,
        answers with its own call setup). When it closes, its lines go to Calls.desk_done. True when it opened."""
        self.desk_calling = {"since": since, "reason": reason, "script": script[:4000]}
        opening = "OK, here then."
        ok, _ = self.say(opening, wait=True)
        blocked = self.blocked()
        if not ok or blocked:
            self.desk_calling = None
            calls = self.app.modules.get("calls")
            if calls is not None and hasattr(calls, "_desk_fallback"):
                calls._desk_state(since, "taken", "desk")
                calls._desk_fallback({"since": since})  # the phone after all
            return False
        self._talk_line(self.app.name, opening)
        self.portal.invite(opening, float(self.setting("listen.follow_s") or 20))
        return True

    def offer_checkin(self, name: str) -> None:
        """(0.9.1, L35) The greeting just offered the check-in that waited: a yes said within CHECKIN_OFFER_S takes it
        here."""
        self._checkin_offer = (name, time.monotonic())

    def _take_checkin_offer(self, text: str) -> bool:
        off, self._checkin_offer = self._checkin_offer, None
        if off is None or time.monotonic() - off[1] > CHECKIN_OFFER_S or not SAID_YES.match((text or "").strip()):
            return False
        calls = self.app.modules.get("calls")
        got = calls.desk_checkin(off[0]) if calls is not None and self.app.is_on("calls") else None
        if not got:
            return False
        self.desk_calling = {"since": got[0], "reason": got[1], "script": got[2][:4000]}
        return True

    def desk_call_line(self, text: str) -> str:
        """The turn as your AI gets it during a call at the desk: the call's steps first, then what you said."""
        dc = self.desk_calling
        if not dc:
            return text
        return (f"[A call taken at the desk: {dc['reason']}. Go through it as the call would, one question at a time, "
                f"briefly, as spoken words. Its steps:\n{dc['script']}]\n\nThey said: {text}")  # fmt: skip

    def _desk_chat(self, said: str, answer: str, how: str = "spoken") -> None:
        """(0.9.1, calls.chat_desk) Your turn at the desk and its answer, into the phone app's and the dashboard's
        "Desk" chat. Only your own turns reach here (a guest's returned before). Never raises."""
        calls = self.app.modules.get("calls")
        if calls is None or not self.app.is_on("calls") or not hasattr(calls, "chat"):
            return
        try:
            calls.chat.desk_turn(said, answer, how)
        except Exception as e:
            self.app.events.emit("voice_failed", part="desk chat", error=f"{type(e).__name__}"[:100])

    def _talk_line(self, who: str, text: str) -> None:
        """(after_talk) One text line of this conversation, in memory until it closes (at most TALK_MAX lines)."""
        text = (text or "").strip()
        if text and (self.setting("listen.after_talk") or self.desk_calling) and len(self._talk) < TALK_MAX:
            self._talk.append({"who": who, "text": text[:4000]})

    def after_talk(self, lines: list[dict]) -> None:
        """(0.9.0, voice.listen.after_talk) A talk at the desk ended (the portal closed) with at least one turn of
        yours: its text lines go where a call's do (Calls.save_transcript: the transcript, its gist and open threads;
        the AI's look back only when the talk used tools, which a desk talk's lines don't say, so not), or, with Phone
        calls off, to open threads alone; and one line in the day's note, in Kurooto's own "Desk talks" section.
        Never sound, never a guest's turn. Never raises."""
        yours = sum(1 for x in lines if x.get("who") != self.app.name)
        if not yours:
            return
        try:
            calls = self.app.modules.get("calls")
            if calls is not None and self.app.is_on("calls"):
                calls.save_transcript({"lines": lines, "purpose": "a talk at the desk", "layer": "desk"})
            else:
                from kurooto.core import threads

                threads.from_call(self.app, lines)
            from kurooto.core.clock import now
            from kurooto.core.tools import add_to_section, write_note_file
            from kurooto.modules import daily

            t = now()
            f = daily.note_path(self.app, t.date())
            if f.is_file():
                old = f.read_text(encoding="utf-8")
            else:  # a new day's note, as daily.append makes it
                from kurooto.core import layout

                old = layout.frontmatter(self.app, "daily", f, agent=False, bare=True) + f"# {t.date().isoformat()}\n"
            line = f"- {t:%H:%M} a talk at the desk ({yours} turn{'s' if yours != 1 else ''} of yours)"
            write_note_file(f, add_to_section(old, "Desk talks", line))
            self.app.events.emit("voice_after_talk", lines=len(lines))
        except Exception as e:
            self.app.events.emit("voice_failed", part="after the talk", error=f"{type(e).__name__}"[:100])

    def mirror(self, text: str) -> None:
        """(0.9.0, voice.mirror_to_chat) What it says aloud by itself, as a Kurooto message in the phone app's and the
        dashboard's Chat (never Telegram), and kept for the next typed turn (unasked_line). Never raises."""
        if not self.setting("mirror_to_chat") or not (text or "").strip():
            return
        self._unasked = (time.time(), text.strip()[:600])
        calls = self.app.modules.get("calls")
        if calls is None or not self.app.is_on("calls") or getattr(calls, "chat", None) is None:
            return
        try:
            calls.chat.say(text.strip(), title="Said aloud at your desk")
        except Exception as e:
            self.app.events.emit("voice_failed", part="mirror to chat", error=f"{type(e).__name__}"[:100])

    def unasked_line(self, within_s: float = UNASKED_S) -> str:
        """(mirror_to_chat) For the next typed turn (modules/chat.py), once: what it said aloud by itself in the last
        `within_s` seconds, so a typed reply to it isn't taken bare. "" otherwise."""
        got, self._unasked = self._unasked, None
        if not got or not self.setting("mirror_to_chat") or time.time() - got[0] > within_s:
            return ""
        return f'You just said this aloud at their desk, unasked: "{got[1]}". What they type next may answer it.'

    # ---------------------------------------------------------------------------------------- running
    def start(self) -> None:
        self._old_mute()
        self.every("learn", NIGHT_AT, lambda p: _gated(self.app, lambda: self.learn_nightly(p)), thread=True)
        if not self._watching:
            self.app.jobs.watchers.append(self._job_done)
            self._watching = True
        hooks = getattr(self.app.notifier, "on_deliver", None)
        if hooks is not None and self.spoken_message not in hooks:  # (0.9.1, voice.speak.messages)
            hooks.append(self.spoken_message)

    def stop(self) -> None:
        super().stop()
        hooks = getattr(self.app.notifier, "on_deliver", None)
        if hooks is not None and self.spoken_message in hooks:
            hooks.remove(self.spoken_message)
        self.portal.close("turned off")
        self.live.close()
        self.live.reader.close()
        self.speaker.stop()
        self._stop_listening("turned off")
        self._tts = self._stt = None
        self._warmed.clear()  # (warm_up) loaded afresh next time: warmed afresh
        if self.voiceid.session is not None:  # (voice id) an enrolment ends with Voice
            self.voiceid.session.command("stop")
        self.voiceid.drop_model()

    async def background(self, stop: asyncio.Event) -> None:
        try:
            while not stop.is_set():
                why = self.blocked()
                if why != self.blocked_why:
                    self.blocked_why = why
                    self.app.events.emit("voice_listening", on=not why, why=why)
                if why:
                    self.portal.close(why)
                    self.live.close()  # (0.15.0) a session kept after a conversation too
                    self._stop_listening(why)
                elif self.listener is None or not self.listener.running():
                    self._start_listening()
                if not self.voiceid.on():  # (voice id) switched off: its model goes at once
                    self.voiceid.drop_model()
                s = self.voiceid.session
                if s is not None and self.muted():  # mute ends an enrolment
                    s.command("stop")
                self.portal.tick()
                self.room.mode()  # (0.9.2) a mode past its time ends now (its event, the pages told)
                self.live.tick()  # (0.9.2) an unused prewarmed Live session closes; the breaker's probe
                self.look_tick()
                self._face_hold()
                try:
                    await asyncio.wait_for(stop.wait(), timeout=1)
                except TimeoutError:
                    pass
        finally:
            self._stop_listening("stopped")

    def _start_listening(self) -> None:
        if self.listener is not None and self.listener.error:  # the microphone failed: told once, tried again later
            self.mic_error, self.listener = self.listener.error, None
            self.app.events.emit("voice_failed", part="microphone", error=self.mic_error)
            self._retry_at = time.monotonic() + RETRY_S
        if time.monotonic() < self._retry_at:
            return
        self.parts.importable()
        from kurooto.modules.voice import audio

        try:
            vad = audio.Silero(self.parts.path("silero_vad.onnx")) if self.parts.has_model("vad") else audio.Energy()
            wake = None
            ww = str(self.setting("listen.wake_word") or "")
            model = Path(ww).expanduser() if ww.strip() else None  # your own openWakeWord model, when you gave one
            if model is not None and model.is_file() and self.parts.has_package("wake"):
                wake = audio.Wake(
                    model, self.parts.path("melspectrogram.onnx"), self.parts.path("embedding_model.onnx")
                )
            self.stt()  # loaded before the microphone opens: the first words aren't kept waiting
        except Exception as e:
            self.app.events.emit("voice_failed", part="listening", error=f"{type(e).__name__}: {e}"[:300])
            self.mic_error = f"couldn't start listening: {type(e).__name__}"
            self._retry_at = time.monotonic() + RETRY_S
            return
        self.mic_error = ""
        if self._worker is None or not self._worker.is_alive():
            self._worker = threading.Thread(target=self._work_loop, name="voice-hear", daemon=True)
            self._worker.start()
        self.aec = self._new_aec()
        self.listener = audio.Listener(
            self._ears_mic(),
            vad,
            wake,
            on_speech=self._heard_audio,
            on_level=self._level,
            on_start=self._stretch_start,
            hold=lambda: self.speaker.holding() or self.portal.busy,
            wake_threshold=float(self.setting("listen.wake_threshold") or 0.5),
            barge=self.barge,
            gain=self._new_gain(),
            early=self.early if self.setting("listen.early") else None,
            aec=self.aec,
            sooner=self.live.sooner if self.setting("listen.live_early") else None,
        )
        self.listener.start()
        self.portal.state("addressed" if self.portal.open else "listening")
        self._warm()

    # ------------------------------------------------------------------------------------- echo cancelling
    def aec_mode(self) -> str:
        """(0.9.3) voice.listen.aec as "auto", "on" or "off" (True/False read as on/off)."""
        m = self.setting("listen.aec")
        if m is True or m is False:
            return "on" if m else "off"
        m = str(m or "auto").strip().lower()
        return m if m in ("auto", "on", "off") else "auto"

    def _new_aec(self):
        """The listener's echo canceller (aec.py), or None: the switch off, or the speexdsp library missing (aec_why
        says so in /voice and doctor). Its numbers go out as the voice_aec event after each spell of playing."""
        self.aec_why = ""
        if self.aec_mode() == "off":
            return None
        from kurooto.modules.voice import aec as aec_mod

        ok, why = aec_mod.available()
        if not ok:
            self.aec_why = why
            return None
        try:
            return aec_mod.Aec(on_report=lambda r: self.app.events.emit("voice_aec", **r))
        except Exception as e:
            self.aec_why = f"couldn't start ({type(e).__name__})"
            return None

    def aec_reference(self, pcm: bytes, sr: int, outs: list, remote: bool | None = None) -> None:
        """(0.9.3) Speaker._play: this piece is handed to an output (outs: the add-on outputs registered) or this
        computer's player now (remote: False when the last one played here after all). In auto, only while an add-on's
        output is there. The first output's echo_delay_ms (a number or a function giving one: an add-on that measured
        its echo) seeds the delay."""
        a = self.aec
        if a is None:
            return
        mode = self.aec_mode()
        if mode == "off" or (mode == "auto" and not outs):
            return
        seed = None
        for entry in outs:
            seed = _seed(entry[0])
            if seed is not None:
                break
        a.reference(
            pcm, sr, remote=bool(outs) if remote is None else remote, seed_ms=seed if remote is not False else None
        )

    def aec_cut(self) -> None:
        a = self.aec
        if a is not None:
            try:
                a.cut()
            except Exception:
                pass

    def aec_line(self) -> str:
        """(0.9.3) For /voice: "" when it's off; else running or why not, with its last numbers."""
        mode = self.aec_mode()
        if mode == "off" or not self.setting("listen.on"):
            return ""
        if self.aec_why:
            return f"echo cancelling unavailable: {self.aec_why}"
        a = self.aec
        if a is None:
            return ""
        st = a.status()
        bits = [f"echo {st['delay_ms']} ms"] if st["delay_ms"] is not None else []
        if st["erle_db"] is not None:
            bits.append(f"{st['erle_db']:.0f} dB down")
        when = "on add-on outputs" if mode == "auto" else "on"
        return f"echo cancelling {when}" + (f" ({', '.join(bits)})" if bits else "")

    def doctor_checks(self) -> list[tuple]:
        """(0.9.3) `kurooto doctor`: echo cancelling's library (None when the switch is off: not a problem), and the
        gate's local judge when it's set up but can't run (False)."""
        rows: list[tuple] = []
        ok_j, why_j = self.judge_state()
        if ok_j is not None or why_j:
            rows.append(("Voice local judge", ok_j, why_j or "a model on this computer answers"))
        if self.aec_mode() == "off":
            return [*rows, ("Voice echo cancelling", None, "off (voice.listen.aec)")]
        from kurooto.modules.voice import aec as aec_mod

        ok, why = aec_mod.available()
        if ok:
            return [*rows, ("Voice echo cancelling", True, "speexdsp found")]
        return [*rows, ("Voice echo cancelling", None, f"unavailable: {why}; listening works without it")]

    def _ears_mic(self):
        """The microphone the listener reads: voice.listen.device; with voice.degrade.ears and a named one, through
        ears.py, which carries on from this computer's default microphone while the named one is lost."""
        from kurooto.modules.voice import audio

        dev, how = str(self.setting("listen.device") or ""), str(self.setting("audio.backend") or "auto")
        if dev and self._degrades("ears"):
            from kurooto.modules.voice.ears import Ears

            return Ears(dev, how, make=audio.Mic, on_change=self._ears_changed)
        return audio.Mic(dev, how)

    def _stretch_start(self) -> None:
        self._stretch_at = time.monotonic()  # (0.9.2, fast_live) the face's window starts here
        if self.early is not None:
            self.early.reset()
        self.live.ahead()  # (0.15.0) Live's connection opens while you speak, not after
        self.portal.state("hearing")

    def _new_gain(self):
        """(voice.listen.auto_gain, 0.8.17) The listener's audio.Gain, or None when it's off."""
        from kurooto.modules.voice import audio

        if not self.setting("listen.auto_gain"):
            return None
        return audio.Gain(float(self.setting("listen.auto_gain_snr_db") or 6))

    def _gain(self):
        return getattr(self.listener, "gain", None) if self.listener is not None else None

    def _stop_listening(self, why: str) -> None:
        self._face_release()
        if self.listener is not None:
            self.listener.stop()
            self.listener = None
            self._level_buf = bytearray()
            self.barge.reset()
        self.live.sooner.clear()
        if self.aec is not None:
            self.aec.close()
            self.aec = None
            self.publish("voice_state", state="off", portal=self.portal.open, listening=False, why=why)
        while not self._work.empty():  # sound not yet written out is dropped
            try:
                self._work.get_nowait()
            except queue.Empty:
                break

    def _heard_audio(
        self, pcm: bytes, woke: bool, seconds: float, flags: bytes = b"", barge: dict | None = None
    ) -> None:
        """From the listener's thread: queued for writing out (the oldest dropped when it can't keep up). barge: the
        stretch talked over Kurooto (barge.py), with how it was noticed."""
        ended = time.monotonic()  # (need_face) when the stretch ended: the face must be seen around then
        if barge is not None and "text" not in barge and not self.barge.sync and self.speaker.busy:
            threading.Thread(  # (0.9.2) the hearing thread is the one speaking: settle the hold elsewhere first
                target=self._barge_early, args=(pcm, woke, seconds, flags, barge), name="voice-barge-turn", daemon=True
            ).start()
            return
        try:
            self._work.put_nowait((pcm, woke, seconds, flags, barge, ended))
        except queue.Full:
            try:
                self._work.get_nowait()
                self._work.put_nowait((pcm, woke, seconds, flags, barge, ended))
            except (queue.Empty, queue.Full):
                pass

    def _barge_early(self, pcm: bytes, woke: bool, seconds: float, flags: bytes, barge: dict) -> None:
        """(0.9.2, a fix) A stretch that talked over an answer, while the answer is still being said on the hearing
        thread (the usual way's or Gemini Live's): that thread is waiting in the hold, so barge_turn queued behind it
        only ran when the hold gave up (HOLD_MAX_S) and talking over it seemed to do nothing. Here the words are
        written out at once and the hold is settled: told off or a question or a request -> it stops (the answer's
        thread ends; Live's is cut off at Google's end too), anything else -> it carries on. Then barge_turn takes it
        on the hearing thread as before, with these words."""
        text = ""
        try:
            text = self._write_out(pcm)
            means = cut_in(self.gate().matcher.uncall(text).strip())
            if (self.setting("listen.told_off") and told_off(text, self.gate().matcher)) or means == "asks":
                self.speaker.stop()
            elif (self.setting("listen.barge_owner_stops") or means) and (
                who := self._barge_who(pcm, _speech_s(flags, seconds), barge)
            ) is not None:
                barge = {**barge, "who": who}  # (0.9.4) checked once: barge_turn takes this verdict
                stops = self._owner_cut(who) or (means and who.decision != "guest")
                self.speaker.stop() if stops else self.speaker.release()
            elif means:  # (0.16.3) "wait"
                self.speaker.stop()
            else:
                self.speaker.release()
        except Exception as e:
            self.speaker.release()
            self.app.events.emit("voice_failed", part="barge-in", error=f"{type(e).__name__}"[:100])
        self._heard_audio(pcm, woke, seconds, flags, {**barge, "text": text})

    def _work_loop(self) -> None:
        while True:
            item = self._work.get()
            if item is WARM:  # (warm_up) here, so it never runs beside a turn's writing out
                self._warm_stt()
                continue
            self._work_one(*item)

    def _work_one(
        self,
        pcm: bytes,
        woke: bool,
        seconds: float,
        flags: bytes = b"",
        barge: dict | None = None,
        ended: float | None = None,
    ) -> None:
        """One stretch from the listener: a barge-in goes to barge_turn(); an add-on's listen_once takes it while it
        holds, else hear()."""
        try:
            slot = self._once
            if barge is not None:
                self.barge_turn(pcm, flags, barge, ended)
            elif slot is not None and not slot["done"].is_set():
                self._take_once(slot, pcm, seconds, flags)
            else:
                self.hear(Heard(speech=True, wake=woke, seconds=seconds, ended_at=ended), pcm, flags)
        except Exception as e:
            self.app.events.emit("voice_failed", part="hearing", error=f"{type(e).__name__}"[:100])
        finally:
            del pcm

    # -------------------------------------------------------------------------------------- hooks for add-ons
    def listen_once(self, timeout_s: float = 8.0, own: bool = False) -> tuple[str, list[float] | None, float] | None:
        """The next stretch of speech, any voice and without its name, for an add-on: (text, the voice's numbers or
        None, seconds of speech), or None (nothing said within timeout_s, listening blocked or muted, the portal
        open, another holder, voice.addons.listen off). Written out here; never sent to the gate, the portal or the
        AI, never kept. Blocks the caller (call it from the add-on's own thread); the stretch is written out on
        Voice's own hearing thread meanwhile. The voice's numbers come from Voice ID's model when its parts are set
        up (Voice ID itself may be off)."""
        if not self.app.is_on(self.id) or not (own or self.setting("addons.listen")) or self.blocked():
            return None  # own (0.9.1): Kurooto's own spoken_answer, which isn't an add-on's
        if self.listener is None or not self.listener.running() or self.portal.open or self.portal.busy:
            return None
        if not self._once_lock.acquire(blocking=False):
            return None
        slot: dict = {"done": threading.Event(), "taken": False, "got": None, "since": time.monotonic()}
        try:
            self._once = slot
            end = time.monotonic() + max(0.5, min(float(timeout_s or 8.0), ONCE_MAX_S))
            while not slot["done"].wait(0.2):
                if self.blocked() or self.portal_cut():
                    break
                if not slot["taken"] and time.monotonic() > end:
                    break
                if slot["taken"] and time.monotonic() > end + ONCE_WORK_S:
                    break
        finally:
            slot["done"].set()  # a stretch arriving after this goes to hear() as usual
            self._once = None
            self._once_lock.release()
        return slot["got"]

    def _take_once(self, slot: dict, pcm: bytes, seconds: float, flags: bytes) -> None:
        """listen_once's stretch, on the hearing thread: written out and, when Voice ID's parts are here, embedded.
        A stretch with no words (noise) is skipped: it keeps waiting."""
        slot["taken"] = True
        try:
            self._heard_wave(pcm)  # the waveform moves as for any speech
            text = self._write_out(pcm).strip()
            if not text:
                return
            speech_s = sum(1 for f in flags if f) * 512 / 16000 if flags else float(seconds or 0)
            emb = None
            if not self.voiceid.missing_parts():
                try:
                    emb = list(self.voiceid.embed(pcm))
                except Exception:
                    emb = None
            if not slot["done"].is_set():
                slot["got"] = (text, emb, round(speech_s, 2))
                slot["done"].set()
        finally:
            slot["taken"] = slot["got"] is not None
            del pcm

    def _greet_guest(self) -> str:
        """(voice.addons.guest_name) "Hi <name>. " once a conversation when an add-on recognises the guest, else "".
        Made here from a set phrase, never by the AI; the name isn't kept, logged or sent anywhere."""
        if self._guest_hi or not self.setting("addons.guest_name"):
            return ""
        from kurooto.core import guest

        name = guest.addon_name(self.app)
        if not name:
            return ""
        self._guest_hi = True
        return guest.GREET.format(name=name) + " "

    def guest_reply(self, text: str, name: str | None = None, history: list | None = None) -> str | None:
        """One chat turn with someone who isn't the owner, for an add-on: core/guest.py's sealed path (no tools, no
        MCP, none of the owner's notes, memory or history; refusals for commands, actions and his things; the hourly
        cap; voice.speaker_id.guest_brain picks who answers). `name`: theirs, as context; `history`: the add-on's own
        last (said, answer) pairs, at most 4 used (the owner's conversation's turns are never mixed in). Blocks until
        the answer (call it from the add-on's own thread). None when Voice or voice.addons.chat is off."""
        if not self.app.is_on(self.id) or not self.setting("addons.chat"):
            return None
        text = (text or "").strip()[:1500]
        if not text:
            return None
        from kurooto.core import guest

        replies: list[str] = []
        msg = Incoming(
            text=text,
            via="voice",
            voice=True,
            respond=lambda t, buttons=None: replies.append(str(t)),
            speaker="guest",
            speaker_by="addon",
        )
        guest.handle(self.app, msg, name=name or "", turns=[tuple(x)[:2] for x in (history or [])][-4:])
        gid = getattr(msg, "job", None)
        try:
            answer = self._wait_job(msg) if gid else "\n".join(replies)
        finally:
            if gid:  # its words leave the request list once answered (or given up on)
                try:
                    self.app.jobs.forget_guest(gid)
                except Exception as e:
                    self.app.events.emit("voice_failed", part="guest words", error=f"{type(e).__name__}"[:100])
        return answer.strip() or None

    # ----------------------------------------------------------------------------------------- commands
    def commands(self) -> list[Command]:
        return [
            Command(
                "voice",
                "Voice: what it's doing; mute, unmute, stop (stop speaking), say <text>, turns (the last 20, numbers); "
                "id (Voice ID), enrol",
                self._cmd,
                usage="/voice [mute|unmute|stop|say <text>|turns|id [test|retrain|undo today|undo all|mics|forget]|"
                "enrol [again|stop]]",
            ),
            Command(
                "room",
                "Room mode: alone, company, night (quieter) or silent (on screen only); ends by itself",
                self._cmd_room,
                usage="/room [alone|company|night|silent] [2h|30m]",
            ),
        ]

    def callbacks(self) -> dict:
        out = self.voiceid.callbacks()  # vid: Forget my voice / Keep it (a data.delete button, core/tap.py)
        out["vrd"] = self._read_it  # (0.9.0) Read it aloud, under an answer kept quiet with others present
        return out

    def _read_it(self, ref: str, act: str) -> str:
        if act in ("unmute", "leave"):  # (0.15.0) under _old_mute's message
            return self.mute(False, by="you") if act == "unmute" else "OK, I'll stay muted until /voice unmute."
        text = getattr(self, "_unread", "")
        if not text or not self.app.is_on(self.id):
            return "Nothing to read."
        self._unread = ""
        self.speaker.say(text, wait=False)
        return "Reading it."

    # ------------------------------------------------------------------------------------------- Voice ID
    def card(self) -> dict:
        vid = self.voiceid
        if not vid.on():
            line = "Voice ID: off (only your voice can make it act, once it's on and knows your voice)"
        elif vid.enrolled():
            t = vid.template() or {}
            line = f"Voice ID: on · knows your voice ({len(t.get('samples') or [])} samples, " + (
                f"{(t.get('report') or {}).get('grade', '?')})"
            )
        else:
            line = "Voice ID: on · doesn't know your voice yet"
        return {
            "lines": [line],
            "toggles": [
                {"id": "speaker_id.on", "label": "Voice ID: only your voice can make it act", "on": vid.on()},
                {"id": "speaker_id.adapt", "label": "Voice ID: improve over time", "on": bool(vid.s("adapt"))},
            ],
        }

    def card_action(self, act: str, value) -> str:
        if act not in ("speaker_id.on", "speaker_id.adapt"):
            return "There's no such part."
        self.app.settings.set(f"voice.{act}", bool(value))
        self.app.events.emit("voiceid_switch", part=act.split(".")[1], on=bool(value))
        if act == "speaker_id.on" and value and not self.voiceid.enrolled():
            return "Voice ID is on, but it doesn't know your voice yet: open Your voice (Voice ID) to enrol."
        name = "Voice ID" if act == "speaker_id.on" else "Improving over time"
        return f"{name}: {'on' if value else 'off'}."

    def _cmd_id(self, msg: Incoming | None, arg: str) -> str | None:
        vid = self.voiceid
        word, _, rest = (arg or "").strip().partition(" ")
        word = word.lower()
        if word in ("", "status"):
            st = vid.status()
            r = st["report"] or {}
            lines = [vid.line() or "Voice ID: off (voice.speaker_id.on)"]
            if st["enrolled"]:
                th = st["thresholds"] or {}
                lines.append(
                    f"{st['samples']['total']} samples, {r.get('grade', '?')}; thresholds: long "
                    f"{th.get('long', {}).get('accept')}, short {th.get('short', {}).get('accept')}"
                )
                lt = st["last_test"]
                if lt:
                    lines.append(
                        f"Last test ({lt.get('day')}): you {lt.get('me_passed', 0)} of {lt.get('me_tries', 0)}, "
                        f"someone else turned away {lt.get('other_passed', 0)} of {lt.get('other_tries', 0)}"
                    )
            w = st["who"]
            lines.append(f"Since start: {w['owner']} you, {w['guest']} someone else, {w['unsure']} unsure; "
                         f"{st['guest_turns']} guest turns answered.")  # fmt: skip
            devs = st.get("devices") or []
            if devs:
                lines.append(f"Other microphones: {len(devs)} (/voice id mics)")
            lines.append("/voice enrol, /voice id test, retrain, undo today|all, mics, forget; the page: /voice-id")
            return "\n".join(lines)
        if word == "test":
            r = vid.test("me")
            if not r.get("ok"):
                return r.get("message")
            said = {"owner": "That was you", "unsure": "Not sure it was you", "guest": "That was someone else"}
            return f"{said[r['decision']]}, score {r['score']:.2f}."
        if word == "retrain":
            return vid.train(session=None).get("message")
        if word == "undo":
            which = rest.strip().lower()
            if which not in ("today", "all"):
                return "/voice id undo today, or /voice id undo all"
            return vid.undo_adapt(which)["message"]
        if word in ("mics", "mic"):  # (0.9.2) per microphone: list, or use / no / forget one
            return self._cmd_mics(rest)
        if word == "forget":
            text = "Forget your voice? The voice print and its key are deleted; you'd enrol again to use Voice ID."
            if msg is not None:
                msg.reply(text, buttons=[[("Forget my voice", "vid:0:forget"), ("Keep it", "vid:0:keep")]])
                return None
            return text
        return "/voice id [test|retrain|undo today|undo all|mics|forget]"

    def _cmd_mics(self, rest: str) -> str:
        """(0.9.2) /voice id mics: the microphones Voice ID is learning or knows you through; /voice id mic <n>
        use|no|forget."""
        a = rest.strip().split()
        vid = self.voiceid
        if len(a) >= 2:
            return vid.device_answer(a[0], a[1].lower())["message"]
        devs = vid.devices_view()
        if not devs:
            on = "on" if vid.per_device() else "off (voice.speaker_id.per_device)"
            return f"No other microphone yet. Learning on others: {on}."
        words = {"learning": "learning", "weak": "learning (weak so far)", "ready": "ready: say use or no",
                 "on": "in use", "declined": "not used"}  # fmt: skip
        out = []
        for i, d in enumerate(devs, 1):
            grade = f", {d['grade']}" if d.get("grade") else ""
            now = " (listening now)" if d.get("now") else ""
            out.append(f"{i}. {d['name']}{now}: {words.get(d['state'], d['state'])}, {d['samples']} of "
                       f"{d['need']} turns{grade}")  # fmt: skip
        out.append("/voice id mic <number> use|no|forget")
        return "\n".join(out)

    def _cmd_enrol(self, arg: str) -> str:
        a = (arg or "").strip().lower()
        if a in ("stop", "keep", "pause"):
            return self.voiceid.session_cmd(a)["message"]
        r = self.voiceid.start_session(own_words="own" in a, fresh="again" in a.split())  # again: start over
        if not r.get("ok"):
            return r["message"]
        return (
            f"{r['message']} Follow the prompts at the computer (spoken, and on the Your voice page, /voice-id). "
            "/voice enrol stop stops; /voice enrol keep keeps what's done for later."
        )

    def _cmd_captions(self, a: list[str]) -> str:
        """/voice captions [desktop] [on|off]: what it says aloud, on screen too."""
        key = "captions.desktop" if a[:1] == ["desktop"] else "captions.on"
        if a and a[-1] in ("on", "off"):
            self.app.settings.set(f"voice.{key}", a[-1] == "on")
        on, desk = self.setting("captions.on"), self.setting("captions.desktop")
        return (
            f"Live captions are {'on' if on else 'off'}"
            + (f", {'also' if desk else 'not'} as a desktop notification" if on else "")
            + ". /voice captions on|off, /voice captions desktop on|off"
        )

    def _cmd(self, msg: Incoming, arg: str) -> str | None:
        word, _, rest = (arg or "").strip().partition(" ")
        word = word.lower()
        if word in ("id", "enrol", "enroll"):  # (voice id) typed only: never by voice, whoever's voice it is
            if msg is not None and (msg.via == "voice" or msg.voice):
                return NO_VOICE
            return self._cmd_id(msg, rest) if word == "id" else self._cmd_enrol(rest)
        if word == "mute":
            return self.mute(True, by="you")
        if word == "unmute":
            return self.mute(False, by="you")
        if word == "stop":
            self.speaker.stop()
            return "Stopped speaking."
        if word == "say":
            ok, why = self.say(rest, wait=False)
            return "Saying it." if ok else why
        if word == "captions":  # (0.16.1)
            return self._cmd_captions(rest.lower().split())
        if word == "turns":  # (0.9.2, voice.listen.trace) the last turns, numbers only
            if not self.setting("listen.trace"):
                return "The turn record is off (voice.listen.trace)."
            sp = fast.spread(self.timings)
            tail = fast.spread_line(sp, len(self.timings)) if sp else ""
            return self.trace.table() + (f"\n{tail}" if tail else "")
        h = self.heard
        ok, why = self.ready()
        return (
            f"Voice: {self.line()}" + ("" if ok else f"\n{why}") + ("\nMuted." if self.muted() else "")
            + f"\nHeard since start: {h[ADDRESSED]} to me, {h[CHATTER]} chatter, {h[NOISE]} noise (words of the last "
            "two are never kept)."
            + (f"\nLearned: {self.learned_line()}." if self.learned_line() else "")
            + (f"\n{fast.line(self.speed())}" if self.setting("listen.timing") and self.timings else "")
            + (f"\n{fast.spread_line(fast.spread(self.timings), len(self.timings))}"
               if self.setting("listen.timing") and self.timings else "")
            + (f"\n{self.live.line()}" if self.live.line() else "")
            + "\n/voice mute, /voice unmute, /voice stop, /voice say <text>, /voice captions, /voice turns; "
            "/voice id (Voice ID), /voice enrol"
        )  # fmt: skip


def _num(v, default: float) -> float:
    """A number setting; 0 stays 0 (a dwell of 0 opens on the first look), anything unreadable is the default."""
    try:
        return default if v is None else float(v)
    except (TypeError, ValueError):
        return default


def _drowsing(app) -> bool:
    try:
        from kurooto.mind import sleep
    except ImportError:
        return False
    try:
        return sleep.state(app) in ("asleep", "drowsy") or sleep.resting(app)
    except Exception:
        return False


def _asleep(app) -> bool:
    """(0.8.18) A look can't open the conversation while Kurooto is asleep; drowsy, or woken inside its window, it can
    (a look is you starting the talk)."""
    try:
        from kurooto.mind import sleep
    except ImportError:
        return False
    try:
        return sleep.asleep(app)
    except Exception:
        return False


def _sleeping(app) -> bool:
    """(0.8.18) Asleep with mind.sleep.senses_off on: Voice doesn't listen."""
    try:
        from kurooto.mind import sleep

        return sleep.senses_off(app)
    except Exception:
        return False


def pause_after(tts, part: str, sr: int) -> bytes:
    """The silence after a piece when another follows (16-bit, at the piece's rate). kokoro-onnx trims the silence at
    both ends of what it makes and puts a pause back only between the batches it joins itself (0.25 s after a
    sentence, 0.1 s after a clause), so pieces made one at a time ran into each other with no breath between; this is
    its own pause, put back. Piper keeps its silence, so it gets none."""
    if getattr(tts, "name", "") != "kokoro":
        return b""
    return bytes(2 * int(sr * (0.25 if part.rstrip()[-1:] in ".!?" else 0.1)))


def _edges(pcm: bytes, seconds: float = 2.0) -> bytes:
    """(voice id) The first and last `seconds` of the sound with a short silence between: enough to hear its name
    called, first or last, without writing out the rest. Short sound comes back whole (the same object)."""
    n = int(seconds * 16000) * 2
    if len(pcm) <= 2 * n + 16000:
        return pcm
    return pcm[:n] + bytes(6400) + pcm[-n:]
