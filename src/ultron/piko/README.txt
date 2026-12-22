PIKO  |  Windows desktop companion

Extract the entire folder to a writable location. Install Node.js LTS from
https://nodejs.org/ if needed. Double-click Start.cmd. The first launch uses
npm to download Electron. Keep the console open. Drag to move, click for a
heart, right-click to change size, preview a state or quit.

To use the character inside your own web or Electron interface, copy panda.js,
load it as a regular script, and call new Panda(canvas) on a square canvas.
See index.html for pointer input. Call p.setState('speaking') when speech
begins, p.setState('idle') when it ends, p.tap() for a heart, p.stop() on removal.

For a separate Python desktop copilot, save this function in a Python file
inside the extracted Piko folder and import it from your assistant.

from pathlib import Path
def panda_state(mode):
    Path(__file__).with_name("state.txt").write_text(mode, encoding="utf-8")

Call panda_state("listening") on microphone start, "thinking" during model
inference, "speaking" during voice playback, "idle" on completion or error,
and "sleeping" on standby. Piko reads changed text every 200 ms. A manual
menu selection lasts until the text changes. Clicks update tap.txt with a
Unix timestamp in milliseconds. Watch for changes after startup if you want
to open your chat on click. No microphone or AI service is included.

Play mode
After 15 seconds with a stationary pointer in idle mode, Piko chooses
a six-second activity. Moving the pointer cancels automatic play.
Right-click to choose a move or turn automatic play off for this session.
Manual moves run once, even if you move the mouse. Tap to interrupt.
A new copilot state interrupts play. Only the idle state allows autoplay.
