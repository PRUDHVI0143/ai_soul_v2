import { createRef } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { beforeEach, describe, expect, it, vi } from 'vitest';

vi.hoisted(() => {
  if (typeof globalThis.location === 'undefined') {
    Object.defineProperty(globalThis, 'location', {
      configurable: true,
      writable: true,
      value: { search: '' },
    });
  }
});

describe('VisionMode HUD', () => {
  beforeEach(() => {
    vi.resetModules();
    Object.defineProperty(globalThis, 'location', {
      configurable: true,
      writable: true,
      value: { search: '' },
    });
  });

  it('renders camera HUD, one-tap Ask action, gesture toggle, and sandboxed tracker', async () => {
    const { IN_APP, VisionMode, visionFrame } = await import('./VisionMode');
    expect(IN_APP).toBe(false);
    expect(visionFrame.grab()).toBeNull();

    const html = renderToStaticMarkup(
      <VisionMode
        onExit={vi.fn()}
        onGesture={vi.fn()}
        onFloat={vi.fn()}
        miniRef={createRef<(() => void) | null>()}
        busy={false}
      />,
    );

    expect(html).toContain('aria-label="Vision mode camera"');
    expect(html).toContain('VISION · starting camera');
    expect(html).toContain('Ask: What is this?');
    expect(html).toContain('Mini');
    expect(html).toContain('Mirror on');
    expect(html).toContain('Gestures loading…');
    expect(html).toContain('Exit vision');
    expect(html).toContain('/vision-tracker/index.html');
    expect(html).toContain('sandbox="allow-scripts"');
  });

  it('detects desktop ?app=1 mode for IN_APP', async () => {
    Object.defineProperty(globalThis, 'location', {
      configurable: true,
      writable: true,
      value: { search: '?app=1' },
    });
    const { IN_APP } = await import('./VisionMode');
    expect(IN_APP).toBe(true);
  });

  it('projects tracking coordinates accurately when mirrored and unmirrored', async () => {
    const { projectBox, projectX } = await import('./VisionMode');
    // Video 1000x500 fitted into canvas 1000x500 (scale=1, ox=0, oy=0)
    expect(projectX(0.2, 1000, 0, 1000, 1, false)).toBe(200);
    expect(projectX(0.2, 1000, 0, 1000, 1, true)).toBe(800);

    // Box x=0.1, y=0.2, w=0.3, h=0.4 must always satisfy x1 <= x2
    const unmirrored = projectBox([0.1, 0.2, 0.3, 0.4], 1000, 0, 0, 1000, 500, 1, false);
    const mirrored = projectBox([0.1, 0.2, 0.3, 0.4], 1000, 0, 0, 1000, 500, 1, true);
    [100, 100, 400, 300].forEach((v, i) => expect(unmirrored[i]).toBeCloseTo(v, 6));
    [600, 100, 900, 300].forEach((v, i) => expect(mirrored[i]).toBeCloseTo(v, 6));
  });
});
