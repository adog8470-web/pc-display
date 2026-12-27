# PC Display

A Windows dashboard that sends live PC and audio readings to an Arduino display. The hardware folder includes three enclosure revisions.

![Exploded view of the third enclosure](case/v3/Exploded.png)

## Run the desktop app

Use a Windows Python environment with the packages in [requirements.txt](requirements.txt). Check the serial port in [monitor.py](monitor.py) before connecting the display.

~~~powershell
python -m pip install -r requirements.txt
python app.py
~~~

## Choose a revision

- [PC display firmware](firmware/PCDisplay/PCDisplay.ino) uses Arduino GFX. The earlier screen sketch is separate.
- [V3 enclosure guide](case/v3/Fit%20and%20assembly.pdf) and [assembly STEP](case/v3/Assembly.step) describe the same revision.
- [Earlier enclosure](case/v2/Start%20here.md) is kept for comparison. Sliced printer jobs are not included.

Keep local serial preferences, logs and runtime data out of commits.
