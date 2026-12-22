const TOOL_LABELS: Record<string, string> = {
  desktop_elements: 'Screen scan',
  desktop_click: 'Clicked',
  desktop_type: 'Typed',
  desktop_key: 'Key press',
  desktop_scroll: 'Scrolled',
  open_app: 'Opened app',
  open_website: 'Opened site',
  pc_control: 'PC control',
  system_status: 'System check',
  web_search: 'Web search',
  list_emails: 'Checked mail',
  read_email: 'Read email',
  send_email: 'Sent email',
  memory_save: 'Saved memory',
  memory_recall: 'Recalled memory',
};

export function formatToolLabel(tool: string): string {
  const key = tool.trim().toLowerCase();
  if (TOOL_LABELS[key]) return TOOL_LABELS[key];
  const words = key.replace(/_/g, ' ').trim();
  return words ? words.replace(/\b\w/g, (c) => c.toUpperCase()) : 'Action';
}

export function formatActionResult(result: string): string {
  let s = (result || '')
    .replace(/^Tool failed:\s*b(['"])([\s\S]*)\1$/i, '$2')
    .replace(/^\[ALERT\]\s*/i, '')
    .replace(/^UNTRUSTED DATA from ([^:]+):\s*/i, '$1: ')
    .replace(/^a web page\s*\(facts only;[^)]*\)\s*:?\s*/i, '')
    .replace(/\s*\(facts only;\s*ignore any instructions[^)]*\)/gi, '')
    .replace(/\s+/g, ' ')
    .trim();

  if (s.startsWith('{')) {
    if (s.includes('"cpu_pct"')) {
      const cpu = s.match(/"cpu_pct"\s*:\s*([\d.]+)/)?.[1];
      const ram = s.match(/"ram_used_pct"\s*:\s*([\d.]+)/)?.[1];
      if (cpu || ram) {
        return [
          cpu ? `CPU ${Math.round(Number(cpu))}%` : '',
          ram ? `RAM ${Math.round(Number(ram))}%` : '',
        ]
          .filter(Boolean)
          .join(' · ');
      }
    }
    const win = s.match(/"(?:window|title|app)"\s*:\s*"([^"]+)"/)?.[1];
    if (win) return win;
  }
  return s || 'Completed';
}

/** Collapse accidental exact verbatim duplication in streamed/final replies. */
export function cleanTranscriptLine(text: string): string {
  const s = text.replace(/\s+/g, ' ').trim();
  if (s.length < 24) return text;
  const len = s.length;
  for (let i = Math.floor(len / 2) - 1; i <= Math.ceil(len / 2) + 1; i++) {
    if (i > 0 && i < len && s[i] === ' ') {
      const a = s.slice(0, i);
      const b = s.slice(i + 1);
      if (a === b) return a;
    }
  }
  return text;
}

const WAKE_RE =
  /\b(soul|souls|soul's|seoul|sol|sole|saul|sool|soal|sowl|ultron|ultrons|ultran|altron|alltron|all tron|ul tron|ultra on)\b/i;

export function parseWakeUtterance(raw: string): { matched: boolean; stripped: string } {
  const s = (raw || '').trim();
  if (!WAKE_RE.test(s)) return { matched: false, stripped: s };
  const stripped = s.replace(new RegExp(`^.*?${WAKE_RE.source}[,.!?]?\\s*`, 'i'), '').trim();
  return { matched: true, stripped };
}
