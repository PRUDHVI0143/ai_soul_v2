import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

vi.mock('../lib/store', () => ({
  useAppStore: (selector: (state: { selectedModel: string; serverInfo: null }) => unknown) =>
    selector({ selectedModel: 'qwen3.5:2b', serverInfo: null }),
}));
vi.mock('../lib/api', () => ({
  checkHealth: () => Promise.resolve(true),
  getBase: () => 'http://127.0.0.1:8000',
}));

import { AboutPage } from './AboutPage';

describe('AboutPage', () => {
  it('renders Soul AI overview, capabilities, license, and attribution', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <AboutPage />
      </MemoryRouter>,
    );

    expect(html).toContain('Soul AI');
    expect(html).toContain('ai_soul_v2');
    expect(html).toContain('https://github.com/PRUDHVI0143/ai_soul_v2');
    expect(html).toContain('Vision Mode');
    expect(html).toContain('Backend PC Maintenance');
    expect(html).toContain('Desktop Companions (Piko');
    expect(html).toContain('Piko');
    expect(html).toContain('Miso');
    expect(html).toContain('Mochi');
    expect(html).toContain('Kiki');
    expect(html).toContain('/companions/piko.png');
    expect(html).toContain('/companions/miso.png');
    expect(html).toContain('/companions/mochi.png');
    expect(html).toContain('/companions/kiki.png');
    expect(html).toContain('How to display Piko on screen');
    expect(html).toContain('Start Soul.cmd');
    expect(html).toContain('soul companion piko');
    expect(html).toContain('Apache License 2.0');
    expect(html).toContain('OpenUltron');
    expect(html).toContain('OpenJarvis');
  });
});
