
#include <Arduino_GFX_Library.h>
#include <math.h>
#include <string.h>

// ==================================================
// DISPLAY SETUP
// ==================================================

constexpr uint8_t TFT_DC = 9;
#if defined(ARDUINO_MINIMA)
constexpr uint8_t TFT_CS[] = {10, 7, 6};
constexpr uint8_t TFT_RST[] = {8, 5, 4};
// Start slowly for breadboard wiring and passive level dividers.
constexpr int32_t TFT_SPI_SPEED = 1000000;
#else
constexpr uint8_t TFT_CS[] = {10};
constexpr uint8_t TFT_RST[] = {8};
constexpr int32_t TFT_SPI_SPEED = GFX_NOT_DEFINED;
#endif

constexpr uint8_t SCREEN_COUNT = sizeof(TFT_CS);
Arduino_GFX *screens[SCREEN_COUNT];
Arduino_GFX *gfx;

// ==================================================
// COLORS
// ==================================================

#if defined(ARDUINO_MINIMA)
constexpr uint16_t BACKGROUND = 0x0000;
constexpr uint16_t BACKGROUND_RING = 0x18E3;
#define DARK    0x630C
#define BLUE    0x3CFF
#else
constexpr uint16_t BACKGROUND = 0x0000;
#define DARK    0x3186
#define BLUE    0x001F
#endif
#define GREEN   0x07E0
#define YELLOW  0xFFE0
#define RED     0xF800
#define CYAN    0x07FF
#define PURPLE  0x901F
#define PINK    0xF81F
#define WHITE   0xFFFF

// ==================================================
// PAGE SETTINGS
// ==================================================

enum DisplayMode {
  CPU_MODE,
  GPU_MODE,
  RAM_MODE,
  BASS_MODE,
  AUDIO_MODE,
  MEDIA_MODE,
  FOCUS_MODE,
  CLOCK_MODE,
  IDLE_MODE,
  OFF_MODE
};

// GAUGE SETTINGS
// ==================================================

const int GAUGE_SEGMENTS = 60;
const int GAUGE_RADIUS = 92;
const int GAUGE_X = 120;
const int GAUGE_Y = 150;

// ==================================================
// BASS VISUALIZER SETTINGS
// ==================================================

const int BASS_BAR_COUNT = 21;
#if !defined(ARDUINO_MINIMA)
const int BASS_BAR_WIDTH = 5;
const int BASS_BAR_GAP = 4;
const int BASS_BASELINE = 120;
const int BASS_MAX_HEIGHT = 48;
#endif

// ==================================================
// NORMAL AUDIO VISUALIZER SETTINGS
// ==================================================

const int AUDIO_BAR_COUNT = 31;
const int AUDIO_BAR_WIDTH = 3;
const int AUDIO_BAR_GAP = 3;
const int AUDIO_BASELINE = 120;
const int AUDIO_MAX_HEIGHT = 35;

struct RenderState {
  DisplayMode mode;
#if defined(ARDUINO_MINIMA)
  bool waitingForPc;
  uint8_t timeValues[5];
  uint8_t bassSegments;
  bool bassHit;
  uint32_t peakFlashAt;
#else
  int bassHeights[BASS_BAR_COUNT];
#endif
  uint16_t gaugeColors[GAUGE_SEGMENTS];
  int percentage;
  int audioHeights[AUDIO_BAR_COUNT];
};

RenderState screenStates[SCREEN_COUNT];
RenderState *state;

// ==================================================
// GAUGE COLOR
// ==================================================

uint16_t getGaugeColor(int value) {
  if (value < 50) return GREEN;
  if (value < 80) return YELLOW;
  return RED;
}

// ==================================================
// CENTERED TEXT
// ==================================================

void drawCenteredText(
  const char *text,
  int y,
  int textSize,
  uint16_t color
) {
  gfx->setTextSize(textSize);
  gfx->setTextColor(color);

  // Built-in font is approximately 6 pixels per character.
  int textWidth = strlen(text) * 6 * textSize;

  int x = (240 - textWidth) / 2;

  gfx->setCursor(x, y);
  gfx->print(text);
}

// ==================================================
// GAUGE BACKGROUND
// ==================================================

void drawGaugeBackground() {
  for (int i = 0; i < GAUGE_SEGMENTS; i++) {

    float angle = PI +
      (PI * i / (GAUGE_SEGMENTS - 1));

    int x = GAUGE_X + cos(angle) * GAUGE_RADIUS;
    int y = GAUGE_Y + sin(angle) * GAUGE_RADIUS;

    gfx->fillCircle(x, y, 4, DARK);

    state->gaugeColors[i] = DARK;
  }
}

// ==================================================
// GAUGE UPDATE
// ==================================================

void updateGauge(int value) {

  // A negative value means the PC has no current reading.
  value = constrain(value, -1, 100);

  int activeSegments =
    map(max(value, 0), 0, 100, 0, GAUGE_SEGMENTS);

  uint16_t activeColor = getGaugeColor(value);

  for (int i = 0; i < GAUGE_SEGMENTS; i++) {

    bool active = i < activeSegments;

    uint16_t color = active ? activeColor : DARK;

    if (state->gaugeColors[i] != color) {

      float angle = PI +
        (PI * i / (GAUGE_SEGMENTS - 1));

      int x = GAUGE_X + cos(angle) * GAUGE_RADIUS;
      int y = GAUGE_Y + sin(angle) * GAUGE_RADIUS;

      gfx->fillCircle(x, y, 4, color);

      state->gaugeColors[i] = color;
    }
  }

  // Keep the percentage centered for every value.
  if (value != state->percentage) {

    // Smaller center clearing area: stays well inside the gauge arc.
    gfx->fillRect(70, 110, 100, 34, BACKGROUND);

    char percentageText[6];
    if (value < 0) strcpy(percentageText, "--");
    else snprintf(
      percentageText,
      sizeof(percentageText),
      "%d%%",
      value
    );

    drawCenteredText(
      percentageText,
      115,
      3,
      WHITE
    );

    state->percentage = value;
  }
}

// ==================================================
// GAUGE PAGE
// ==================================================

void drawBackdrop() {
  gfx->fillScreen(BACKGROUND);
#if defined(ARDUINO_MINIMA)
  gfx->drawCircle(120, 120, 118, 0x2104);
  gfx->drawCircle(120, 120, 116, BACKGROUND_RING);
  gfx->drawCircle(120, 120, 114, 0x1082);
#endif
}

void drawGaugePage(const char *label, int value) {

  drawBackdrop();

  state->percentage = -2;

  drawCenteredText(label, 29, 3, CYAN);

  drawGaugeBackground();

  updateGauge(value);
}

// ==================================================
// BASS MODE PAGE
// ==================================================

#if defined(ARDUINO_MINIMA)
constexpr int BASS_SEGMENT_COUNT = 12;
constexpr int BASS_SEGMENT_SIZE = 10;
constexpr uint16_t BASS_DIM = DARK;
int16_t bassSegmentX[BASS_SEGMENT_COUNT];
int16_t bassSegmentY[BASS_SEGMENT_COUNT];

void drawBassPage() {
  drawBackdrop();
  drawCenteredText("BASS", 105, 4, WHITE);
  // Lay out the fixed meter once so updates only paint changed segments.
  for (int index = 0; index < BASS_SEGMENT_COUNT; ++index) {
    float angle = PI * (0.75f + 1.5f * index / (BASS_SEGMENT_COUNT - 1));
    bassSegmentX[index] = 120 + roundf(cosf(angle) * 78) - BASS_SEGMENT_SIZE / 2;
    bassSegmentY[index] = 112 + roundf(sinf(angle) * 78) - BASS_SEGMENT_SIZE / 2;
  }
  gfx->startWrite();
  for (int index = 0; index < BASS_SEGMENT_COUNT; ++index) {
    gfx->writeFillRectPreclipped(bassSegmentX[index], bassSegmentY[index],
                                BASS_SEGMENT_SIZE, BASS_SEGMENT_SIZE, BASS_DIM);
  }
  gfx->endWrite();
  state->bassSegments = 0;
  state->bassHit = false;
  state->peakFlashAt = 0;
}

void drawPeakFlash(Arduino_GFX *panel, uint16_t color) {
  panel->startWrite();
  for (int x : {62, 170}) {
    for (int y : {90, 149}) {
      panel->writeFastHLine(x, y, 8, color);
      panel->writeFastHLine(x + 2, y + 2, 4, color);
    }
  }
  panel->endWrite();
}

void updateBassVisualizer(const uint8_t *levels) {
  unsigned int sum = 0;
  uint8_t peak = 0;
  for (int index = 0; index < BASS_BAR_COUNT; ++index) {
    sum += levels[index];
    peak = max(peak, levels[index]);
  }
  const int level = (peak * 3 + sum / BASS_BAR_COUNT) / 4;
  if (level >= 92 && !state->bassHit) {
    state->bassHit = true;
    state->peakFlashAt = millis();
    drawPeakFlash(gfx, WHITE);
  } else if (level < 82) {
    state->bassHit = false;
  }
  const int target = (level * BASS_SEGMENT_COUNT + 99) / 100;
  const int previous = state->bassSegments;
  if (target == previous) return;

  gfx->startWrite();
  for (int index = min(target, previous); index < max(target, previous); ++index) {
    uint16_t lit = index < 4 ? BLUE : index < 8 ? CYAN : WHITE;
    gfx->writeFillRectPreclipped(bassSegmentX[index], bassSegmentY[index],
                                BASS_SEGMENT_SIZE, BASS_SEGMENT_SIZE, index < target ? lit : BASS_DIM);
  }
  gfx->endWrite();
  state->bassSegments = target;
}

void tickBassPeak(uint8_t channel) {
  RenderState &bass = screenStates[channel];
  if (bass.peakFlashAt && millis() - bass.peakFlashAt >= 140) {
    drawPeakFlash(screens[channel], BACKGROUND);
    bass.peakFlashAt = 0;
  }
}
#else
void drawBassPage() {

  drawBackdrop();

  drawCenteredText("BASS MODE", 35, 2, CYAN);

  gfx->drawFastHLine(
    22,
    BASS_BASELINE,
    196,
    DARK
  );

  for (int i = 0; i < BASS_BAR_COUNT; i++) {
    state->bassHeights[i] = -1;
  }
}

uint16_t getBassColor(int index) {

  if (index < 7) return CYAN;
  if (index < 14) return PURPLE;

  return PINK;
}
#endif

// Incrementally change the mirrored bars while keeping the original colors and layout.
void drawMirroredBar(int x, int baseline, int width, int height,
                     int previous, uint16_t color) {
  previous = max(previous, 0);
  if (height > previous) {
    gfx->writeFillRectPreclipped(x, baseline - height, width, height - previous, color);
    gfx->writeFillRectPreclipped(x, baseline + previous, width, height - previous, color);
  } else if (height < previous) {
    gfx->writeFillRectPreclipped(x, baseline - previous, width, previous - height, BACKGROUND);
    gfx->writeFillRectPreclipped(x, baseline + height, width, previous - height, BACKGROUND);
    if (!height) gfx->writeFastHLine(x, baseline, width, DARK);
  }
}

// ==================================================
// BASS VISUALIZER UPDATE
// ==================================================

#if !defined(ARDUINO_MINIMA)
void updateBassVisualizer(const uint8_t *levels) {
  gfx->startWrite();
  for (int i = 0; i < BASS_BAR_COUNT; i++) {
    int height = map(levels[i], 0, 100, 0, BASS_MAX_HEIGHT);
    int x = 23 + i * (BASS_BAR_WIDTH + BASS_BAR_GAP);
    drawMirroredBar(x, BASS_BASELINE, BASS_BAR_WIDTH, height,
                    state->bassHeights[i], getBassColor(i));
    state->bassHeights[i] = height;
  }
  gfx->endWrite();
}
#endif

// ==================================================
// NORMAL AUDIO MODE PAGE
// ==================================================

void drawAudioPage() {

  drawBackdrop();

  drawCenteredText("AUDIO", 35, 2, CYAN);

  gfx->drawFastHLine(
    25,
    AUDIO_BASELINE,
    190,
    DARK
  );

  for (int i = 0; i < AUDIO_BAR_COUNT; i++) {
    state->audioHeights[i] = -1;
  }
}

uint16_t getAudioColor(int index) {

  if (index < 10) return BLUE;
  if (index < 21) return CYAN;

  return PURPLE;
}

// ==================================================
// NORMAL AUDIO VISUALIZER UPDATE
// ==================================================

void updateAudioVisualizer(const uint8_t *levels) {
  gfx->startWrite();
  for (int i = 0; i < AUDIO_BAR_COUNT; i++) {
    int height = map(levels[i], 0, 100, 0, AUDIO_MAX_HEIGHT);
    int x = 27 + i * (AUDIO_BAR_WIDTH + AUDIO_BAR_GAP);
    drawMirroredBar(x, AUDIO_BASELINE, AUDIO_BAR_WIDTH, height,
                    state->audioHeights[i], getAudioColor(i));
    state->audioHeights[i] = height;
  }
  gfx->endWrite();
}

// ==================================================
// SERIAL CONTROL
// ==================================================

#if defined(ARDUINO_MINIMA)
uint8_t mediaScreen = 2;
constexpr uint8_t ART_SIZE = 96;
constexpr uint8_t ART_X = 72;
constexpr uint8_t ART_Y = 42;
constexpr uint8_t TITLE_WIDTH = 16;
constexpr uint32_t UNKNOWN_TIME = UINT32_MAX;
constexpr int VOLUME_X = 175, VOLUME_Y = 64, VOLUME_W = 44, VOLUME_H = 76;
constexpr uint8_t NO_VOLUME_SCREEN = 255;
uint8_t volumeScreen = NO_VOLUME_SCREEN;
uint32_t volumeExpiresAt = 0;
constexpr uint8_t IDLE_POINTS = 32;
struct IdleTrace {
  uint32_t frameAt;
  bool drawn;
  int16_t x[IDLE_POINTS], y[IDLE_POINTS];
};
IdleTrace idleTraces[SCREEN_COUNT];

void drawIdlePage(uint8_t channel) {
  drawBackdrop();
  idleTraces[channel].drawn = false;
}

void tickIdle(uint8_t channel) {
  IdleTrace &trace = idleTraces[channel];
  const uint32_t now = millis();
  if (now - trace.frameAt < 60) return;
  trace.frameAt = now;
  Arduino_GFX *panel = screens[channel];
  float phase = (now % 16000UL) * 2 * PI / 16000.0f;
  panel->startWrite();
  if (trace.drawn) {
    for (int i = 0; i < IDLE_POINTS; i++)
      panel->writeFillRectPreclipped(trace.x[i], trace.y[i], 2, 2, BACKGROUND);
  }
  for (int i = 0; i < IDLE_POINTS; i++) {
    const float u = float(i) / IDLE_POINTS;
    float x, y;
    if (channel == 2) {
      // A fine traveling wave on the first physical screen.
      x = 45 + 150 * u;
      y = 120 + 38 * sinf(2 * PI * u - 2 * phase) + 14 * sinf(6 * PI * u + phase);
    } else if (channel == 1) {
      // Two twisted orbits, with clearance for the volume meter.
      float angle = 2 * PI * u + phase;
      x = 113 + 49 * cosf(angle);
      y = 120 + 56 * sinf(2 * angle + phase);
    } else {
      // A rotating flower traced by individual pixels.
      float angle = 2 * PI * u;
      float radius = 47 + 26 * cosf(5 * angle - 2 * phase);
      x = 120 + radius * cosf(angle + phase);
      y = 120 + radius * sinf(angle + phase);
    }
    trace.x[i] = roundf(x);
    trace.y[i] = roundf(y);
    uint16_t color = (i % 8 == 0) ? WHITE : channel == 2 ? CYAN : channel == 1 ? PINK : BLUE;
    int size = i % 8 == 0 ? 2 : 1;
    panel->writeFillRectPreclipped(trace.x[i], trace.y[i], size, size, color);
  }
  panel->endWrite();
  trace.drawn = true;
}

void drawArtworkPlaceholder() {
  gfx->fillRect(ART_X, ART_Y, ART_SIZE, ART_SIZE, DARK);
  drawCenteredText("NO ART", 86, 1, WHITE);
}

void drawMediaTiming(uint32_t elapsed, uint32_t duration, bool playing) {
  char left[12] = "--:--", right[12] = "--:--", label[28];
  if (elapsed != UNKNOWN_TIME)
    snprintf(left, sizeof(left), "%lu:%02lu", (unsigned long)elapsed / 60, (unsigned long)elapsed % 60);
  if (duration != UNKNOWN_TIME)
    snprintf(right, sizeof(right), "%lu:%02lu", (unsigned long)duration / 60, (unsigned long)duration % 60);
  snprintf(label, sizeof(label), "%s / %s", left, right);
  gfx->fillRect(42, 197, 156, 10, BACKGROUND);
  drawCenteredText(label, 197, 1, playing ? CYAN : WHITE);
  gfx->fillRect(60, 214, 120, 4, DARK);
  if (elapsed != UNKNOWN_TIME && duration != UNKNOWN_TIME && duration > 0) {
    int width = (uint64_t)min(elapsed, duration) * 120 / duration;
    if (width) gfx->fillRect(60, 214, width, 4, CYAN);
  }
}

void drawMediaPage() {
  drawBackdrop();
  drawCenteredText("NOW PLAYING", 25, 1, CYAN);
  drawArtworkPlaceholder();
  drawMediaTiming(UNKNOWN_TIME, UNKNOWN_TIME, false);
}

void drawVolumePopup(uint8_t percent, uint8_t direction) {
  gfx->fillRoundRect(VOLUME_X, VOLUME_Y, VOLUME_W, VOLUME_H, 5, 0x112B);
  gfx->drawRoundRect(VOLUME_X, VOLUME_Y, VOLUME_W, VOLUME_H, 5, DARK);
  gfx->setTextSize(1);
  gfx->setTextColor(WHITE);
  gfx->setCursor(188, 70);
  gfx->print("VOL");
  gfx->drawRect(187, 83, 11, 36, DARK);
  const int fill = direction == 3 ? 0 : percent * 34 / 100;
  if (fill) gfx->fillRect(188, 118 - fill, 9, fill, CYAN);
  if (direction == 1) gfx->fillTriangle(205, 98, 211, 98, 208, 92, CYAN);
  if (direction == 2) gfx->fillTriangle(205, 92, 211, 92, 208, 98, CYAN);
  char label[6];
  if (direction == 3) strcpy(label, "MUTE");
  else snprintf(label, sizeof(label), "%u%%", static_cast<unsigned int>(percent));
  gfx->setCursor(VOLUME_X + (VOLUME_W - 6 * strlen(label)) / 2, 126);
  gfx->print(label);
  volumeScreen = mediaScreen;
  volumeExpiresAt = millis() + 1400;
}

void expireVolumePopup() {
  if (volumeScreen == NO_VOLUME_SCREEN || int32_t(millis() - volumeExpiresAt) < 0) return;
  if (screenStates[volumeScreen].mode == MEDIA_MODE || screenStates[volumeScreen].mode == IDLE_MODE)
    screens[volumeScreen]->fillRect(VOLUME_X, VOLUME_Y, VOLUME_W, VOLUME_H, BACKGROUND);
  volumeScreen = NO_VOLUME_SCREEN;
}

void drawTimePage(const char *label) {
  drawBackdrop();
  gfx->drawCircle(120, 120, 103, DARK);
  drawCenteredText(label, 55, 2, CYAN);
}

void updateFocus(const uint8_t *values) {
  unsigned int remaining = (static_cast<unsigned int>(values[0]) << 8) | values[1];
  unsigned int duration = (static_cast<unsigned int>(values[2]) << 8) | values[3];
  const char *labels[] = {"READY", "RUNNING", "PAUSED", "COMPLETE"};
  const uint8_t phase = min(values[4], uint8_t(3));
  if (memcmp(values, state->timeValues, 2) || phase != state->timeValues[4]) {
    char digits[7];
    snprintf(digits, sizeof(digits), "%02u:%02u", remaining / 60, remaining % 60);
    gfx->fillRect(42, 99, 156, 40, BACKGROUND);
    drawCenteredText(digits, 99, 5, phase == 3 ? GREEN : WHITE);
  }
  if (phase != state->timeValues[4]) {
    gfx->fillRect(50, 154, 140, 17, BACKGROUND);
    drawCenteredText(labels[phase], 154, 2, phase == 3 ? GREEN : CYAN);
  }
  gfx->fillRect(58, 181, 124, 5, DARK);
  if (duration && remaining) {
    int width = 124UL * min(remaining, duration) / duration;
    if (width) gfx->fillRect(58, 181, width, 5, CYAN);
  }
}

void updateClock(const uint8_t *values) {
  const uint8_t hour = values[0] % 12;
  char digits[7], details[10];
  snprintf(digits, sizeof(digits), "%u:%02u", hour ? hour : 12, values[1]);
  snprintf(details, sizeof(details), ":%02u %s", values[2], values[0] >= 12 ? "PM" : "AM");
  if (state->timeValues[0] != values[0] || state->timeValues[1] != values[1]) {
    gfx->fillRect(42, 99, 156, 40, BACKGROUND);
    drawCenteredText(digits, 99, 5, WHITE);
  }
  gfx->fillRect(68, 154, 104, 17, BACKGROUND);
  drawCenteredText(details, 154, 2, CYAN);
}
#endif

// R3 frames start with the mode digit. R4 frames add a screen digit before it.
// Both use two hex digits per value and a newline. 0xFF means unavailable.
// ACKs echo the prefix after the screen's draw operations finish.
void selectPage(uint8_t screen, DisplayMode mode, const uint8_t *values) {
  gfx = screens[screen];
  state = &screenStates[screen];
  bool changed = mode != state->mode;
#if defined(ARDUINO_MINIMA)
  if (mode == OFF_MODE) {
    if (changed) {
      gfx->fillScreen(0);
      gfx->displayOff();
    }
    state->mode = mode;
    return;
  }
  if (state->mode == OFF_MODE) gfx->displayOn();
#endif
  state->mode = mode;

  if (mode <= RAM_MODE) {
    const char *label = mode == CPU_MODE ? "CPU" : mode == GPU_MODE ? "GPU" : "RAM";
    int value = values[0] == 255 ? -1 : values[0];
    if (changed) drawGaugePage(label, value);
    else updateGauge(value);
  } else if (mode == BASS_MODE) {
    if (changed) drawBassPage();
    updateBassVisualizer(values);
  } else if (mode == AUDIO_MODE) {
    if (changed) drawAudioPage();
    updateAudioVisualizer(values);
  }
#if defined(ARDUINO_MINIMA)
  else if (mode == MEDIA_MODE || mode == IDLE_MODE) {
    if (mode == MEDIA_MODE || screen == 1) mediaScreen = screen;
    if (changed) {
      if (mode == IDLE_MODE) drawIdlePage(screen);
      else drawMediaPage();
    }
  } else {
    uint8_t count = mode == FOCUS_MODE ? 5 : 3;
    if (changed) {
      drawTimePage(mode == FOCUS_MODE ? "FOCUS TIMER" : "LOCAL TIME");
      memset(state->timeValues, 255, sizeof(state->timeValues));
    }
    if (memcmp(values, state->timeValues, count) != 0) {
      if (mode == FOCUS_MODE) updateFocus(values);
      else updateClock(values);
      memcpy(state->timeValues, values, count);
    }
  }
#endif
}

int hexDigit(char digit) {
  if (digit >= '0' && digit <= '9') return digit - '0';
  if (digit >= 'a' && digit <= 'f') return digit - 'a' + 10;
  return -1;
}

bool readHexByte(const char *hex, uint8_t &value) {
  int high = hexDigit(hex[0]);
  int low = hexDigit(hex[1]);
  if (high < 0 || low < 0) return false;
  value = high * 16 + low;
  return true;
}

#if defined(ARDUINO_MINIMA)
void processMedia(const char *frame, uint16_t length) {
  DisplayMode mode = screenStates[mediaScreen].mode;
  if (mode != MEDIA_MODE && !(mode == IDLE_MODE && frame[0] == 'V')) return;
  gfx = screens[mediaScreen];
  if (frame[0] == 'M') {
    char lines[2][TITLE_WIDTH + 1] = {};
    uint8_t line = 0, column = 0;
    for (uint16_t i = 1; i < length; ++i) {
      char c = frame[i];
      if (c == '\t' && line == 0) {
        line = 1;
        column = 0;
      } else {
        if (c < 32 || c > 126 || column >= TITLE_WIDTH) return;
        lines[line][column++] = c;
      }
    }
    gfx->fillRect(20, 148, 200, 40, BACKGROUND);
    drawCenteredText(lines[0], lines[1][0] ? 152 : 163, 2, WHITE);
    if (lines[1][0]) drawCenteredText(lines[1], 172, 2, WHITE);
    drawArtworkPlaceholder();
  } else if (frame[0] == 'T') {
    if (length != 19) return;
    uint8_t values[9];
    for (uint8_t i = 0; i < sizeof(values); i++)
      if (!readHexByte(frame + 1 + i * 2, values[i])) return;
    uint32_t elapsed = 0, duration = 0;
    for (uint8_t i = 0; i < 4; i++) {
      elapsed = (elapsed << 8) | values[i];
      duration = (duration << 8) | values[i + 4];
    }
    drawMediaTiming(elapsed, duration, values[8] == 1);
  } else if (frame[0] == 'V') {
    uint8_t percent, direction;
    if (length != 5 || !readHexByte(frame + 1, percent) || !readHexByte(frame + 3, direction)
        || percent > 100 || direction > 3) return;
    drawVolumePopup(percent, direction);
  } else {
    if (length != 3 + 4 * ART_SIZE) return;
    uint8_t row;
    if (!readHexByte(frame + 1, row) || row >= ART_SIZE) return;
    uint16_t pixels[ART_SIZE];
    for (uint8_t i = 0; i < ART_SIZE; i++) {
      uint8_t high, low;
      if (!readHexByte(frame + 3 + i * 4, high) || !readHexByte(frame + 5 + i * 4, low)) return;
      pixels[i] = (uint16_t(high) << 8) | low;
    }
    gfx->draw16bitRGBBitmap(ART_X, ART_Y + row, pixels, ART_SIZE, 1);
  }
  Serial.print('A');
  Serial.println(frame[0]);
}
#endif

void processFrame(const char *frame, uint16_t length) {
  if (length == 1 && frame[0] == '?') {
    #if defined(ARDUINO_MINIMA)
    Serial.println(F("PCD3N"));
    #else
    Serial.println(F("PCD1"));
    #endif
    return;
  }
#if defined(ARDUINO_MINIMA)
  if (length && (frame[0] == 'M' || frame[0] == 'T' || frame[0] == 'I' || frame[0] == 'V')) {
    processMedia(frame, length);
    return;
  }
#endif

  constexpr uint8_t prefix = SCREEN_COUNT > 1 ? 2 : 1;
  if (length < prefix) return;
  int screen = prefix == 2 ? frame[0] - '0' : 0;
  int page = frame[prefix - 1] - '0';
  if (screen < 0 || screen >= SCREEN_COUNT || page < CPU_MODE) return;
  #if defined(ARDUINO_MINIMA)
  if (page > OFF_MODE) return;
  #else
  if (page > AUDIO_MODE) return;
  #endif

  auto mode = static_cast<DisplayMode>(page);
  uint8_t count = (mode == MEDIA_MODE || mode >= IDLE_MODE) ? 0 : mode == FOCUS_MODE ? 5 : mode == CLOCK_MODE ? 3 :
                  mode == BASS_MODE ? BASS_BAR_COUNT : mode == AUDIO_MODE ? AUDIO_BAR_COUNT : 1;
  if (length != prefix + 2 * count) return;
  uint8_t values[AUDIO_BAR_COUNT];
  for (uint8_t i = 0; i < count; i++) {
    uint8_t value;
    if (!readHexByte(frame + prefix + 2 * i, value)) return;
    if (mode <= AUDIO_MODE && value > 100 && !(count == 1 && value == 255)) return;
    values[i] = value;
  }
#if defined(ARDUINO_MINIMA)
  if (mode == FOCUS_MODE) {
    unsigned int remaining = (static_cast<unsigned int>(values[0]) << 8) | values[1];
    unsigned int duration = (static_cast<unsigned int>(values[2]) << 8) | values[3];
    if (!duration || duration > 5940 || remaining > duration || values[4] > 3) return;
  }
  if (mode == CLOCK_MODE && (values[0] > 23 || values[1] > 59 || values[2] > 59)) return;
#endif

#if defined(ARDUINO_MINIMA)
  if (screenStates[screen].waitingForPc) {
    if (screenStates[screen].mode == mode)
      screens[screen]->fillRect(32, 173, 176, 18, BACKGROUND);
    screenStates[screen].waitingForPc = false;
  }
#endif
  selectPage(screen, mode, values);
  Serial.print('A');
  if (prefix == 2) Serial.print(frame[0]);
  Serial.println(frame[prefix - 1]);
}

void setup() {
  // Keep every panel deselected while setting up the shared SPI bus.
  for (uint8_t screen = 0; screen < SCREEN_COUNT; ++screen) {
    digitalWrite(TFT_CS[screen], HIGH);
    pinMode(TFT_CS[screen], OUTPUT);
  }
  const uint8_t unavailable = 255;
  for (uint8_t screen = 0; screen < SCREEN_COUNT; ++screen) {
    auto *bus = new Arduino_HWSPI(TFT_DC, TFT_CS[screen]);
    screens[screen] = new Arduino_GC9A01(bus, TFT_RST[screen], 0, true);
    screens[screen]->begin(TFT_SPI_SPEED);
    screenStates[screen].mode = AUDIO_MODE;
    selectPage(screen, static_cast<DisplayMode>(screen), &unavailable);
#if defined(ARDUINO_MINIMA)
    drawCenteredText("WAITING FOR PC", 174, 2, CYAN);
    screenStates[screen].waitingForPc = true;
#endif
  }
  Serial.begin(115200);
}

void loop() {
  #if defined(ARDUINO_MINIMA)
  static char frame[3 + 4 * ART_SIZE];
  #else
  static char frame[(SCREEN_COUNT > 1 ? 2 : 1) + 2 * AUDIO_BAR_COUNT];
  #endif
  static uint16_t length = 0;
  static bool overflow = false;

  while (Serial.available()) {
    char byteRead = Serial.read();
    if (byteRead == '\n') {
      if (!overflow) processFrame(frame, length);
      length = 0;
      overflow = false;
    } else if (length < sizeof(frame)) {
      frame[length++] = byteRead;
    } else {
      overflow = true;
    }
  }
#if defined(ARDUINO_MINIMA)
  expireVolumePopup();
  for (uint8_t screen = 0; screen < SCREEN_COUNT; screen++) {
    if (screenStates[screen].mode == IDLE_MODE) tickIdle(screen);
    if (screenStates[screen].mode == BASS_MODE) tickBassPeak(screen);
  }
#endif
}
