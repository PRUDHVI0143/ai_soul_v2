import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router';
import {
  AudioLines,
  Eye,
  MousePointer2,
  Terminal,
  ShieldCheck,
  Sparkles,
  ExternalLink,
  Settings,
  BarChart3,
  Rocket,
  Cpu,
  Scale,
} from 'lucide-react';
import { useAppStore } from '../lib/store';
import { checkHealth, getBase } from '../lib/api';

const APP_VERSION = '1.0.1';
const REPO_URL = 'https://github.com/PRUDHVI0143/ai_soul_v2';

const COMPANIONS = [
  {
    name: 'Piko',
    role: 'Panda companion',
    image: '/companions/piko.png',
    moves: 'Dance, Bounce, Peekaboo, Jumping jacks, Butterfly, Nap',
  },
  {
    name: 'Miso',
    role: 'Reaper companion',
    image: '/companions/miso.png',
    moves: 'Dance, Magic orb, Peekaboo, Swoop, Butterfly, Nap',
  },
  {
    name: 'Mochi',
    role: 'Shiba companion',
    image: '/companions/mochi.png',
    moves: 'Dance, Ball, Peekaboo, Hops, Butterfly, Nap, Wave, Stretch',
  },
  {
    name: 'Kiki',
    role: 'Kitten companion',
    image: '/companions/kiki.png',
    moves: 'Dance, Yarn, Peekaboo, Hops, Butterfly, Nap, Wave, Stretch',
  },
];

const CAPABILITIES = [
  {
    icon: AudioLines,
    title: 'Voice Mode & Neural HUD',
    desc: 'Hands-free wake word, local Whisper speech-to-text, Edge or offline Windows voice output, speaker verification, and orb or humanoid display modes.',
  },
  {
    icon: Eye,
    title: 'Vision Mode',
    desc: 'Single-frame webcam Q&A and label OCR with concise local fallback, sandboxed MediaPipe hand gestures and object brackets, mirror toggle, Spacebar capture, and Document Picture-in-Picture.',
  },
  {
    icon: MousePointer2,
    title: 'Pilot Mode',
    desc: 'Live Windows desktop automation with fast UI element caching, repeated no-change loop guards, risky-action confirmation gates, and double-Esc emergency stop.',
  },
  {
    icon: Terminal,
    title: 'Backend PC Maintenance',
    desc: 'Verified Recycle Bin inspect and empty, honest temp-file cleanup, DNS cache flush with elevation awareness, clipboard clear, startup app listing, CPU/RAM/disk/battery telemetry, and allowlisted terminal checks.',
  },
  {
    icon: ShieldCheck,
    title: 'Safety & Privacy Model',
    desc: 'Local-first mic audio and vision fallback, untrusted-data isolation for camera/web text, explicit yes/cancel gates before destructive actions, and API keys stored outside the repo in ~/.openjarvis/cloud-keys.env.',
  },
  {
    icon: Sparkles,
    title: 'Companions, CLI & Learning',
    desc: 'Interactive desktop companions (Piko, Miso, Mochi, Kiki), the soul terminal CLI, local RAG knowledge base, and LoRA training support.',
  },
];

export function AboutPage() {
  const navigate = useNavigate();
  const selectedModel = useAppStore((s) => s.selectedModel);
  const serverInfo = useAppStore((s) => s.serverInfo);
  const [apiReachable, setApiReachable] = useState<boolean | null>(null);

  useEffect(() => {
    let active = true;
    checkHealth()
      .then((ok) => {
        if (active) setApiReachable(ok);
      })
      .catch(() => {
        if (active) setApiReachable(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const statusColor =
    apiReachable === true
      ? 'var(--color-accent)'
      : apiReachable === false
        ? 'var(--color-error)'
        : 'var(--color-text-tertiary)';
  const statusLabel =
    apiReachable === true ? 'Online' : apiReachable === false ? 'Offline' : 'Checking…';

  return (
    <div className="flex-1 overflow-y-auto px-6 py-10">
      <div className="max-w-4xl mx-auto w-full space-y-8">
        {/* Hero */}
        <header
          className="rounded-2xl p-6"
          style={{
            background: 'var(--color-surface)',
            border: '1px solid var(--color-border)',
          }}
        >
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="flex flex-wrap items-center gap-2.5">
                <h1 className="text-2xl font-semibold tracking-tight" style={{ color: 'var(--color-text)' }}>
                  Soul AI
                </h1>
                <span
                  className="text-xs font-mono px-2.5 py-0.5 rounded-full"
                  style={{
                    background: 'var(--color-accent-subtle)',
                    color: 'var(--color-accent)',
                    border: '1px solid color-mix(in srgb, var(--color-accent) 28%, transparent)',
                  }}
                >
                  v{APP_VERSION}
                </span>
                <span
                  className="text-xs px-2.5 py-0.5 rounded-full"
                  style={{
                    background: 'var(--color-bg-secondary)',
                    color: 'var(--color-text-secondary)',
                    border: '1px solid var(--color-border)',
                  }}
                >
                  ai_soul_v2
                </span>
              </div>
              <p className="text-sm mt-3 max-w-2xl leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>
                A local-first personal AI assistant for Windows with voice, vision, desktop automation,
                safe system maintenance, and interactive companions — designed to run privately on your
                PC with optional cloud fallback.
              </p>
            </div>
            <a
              href={REPO_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors"
              style={{
                background: 'var(--color-bg-secondary)',
                color: 'var(--color-text)',
                border: '1px solid var(--color-border)',
              }}
            >
              GitHub Repository <ExternalLink size={14} />
            </a>
          </div>

          <div className="flex flex-wrap gap-2 mt-5">
            <button
              onClick={() => navigate('/ultron')}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
              style={{
                background: 'var(--color-accent-subtle)',
                color: 'var(--color-accent)',
                border: '1px solid color-mix(in srgb, var(--color-accent) 30%, transparent)',
              }}
            >
              <AudioLines size={13} /> Open Voice &amp; Vision Mode
            </button>
            <button
              onClick={() => navigate('/dashboard')}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
              style={{
                background: 'var(--color-bg-secondary)',
                color: 'var(--color-text-secondary)',
                border: '1px solid var(--color-border)',
              }}
            >
              <BarChart3 size={13} /> Dashboard
            </button>
            <button
              onClick={() => navigate('/settings')}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
              style={{
                background: 'var(--color-bg-secondary)',
                color: 'var(--color-text-secondary)',
                border: '1px solid var(--color-border)',
              }}
            >
              <Settings size={13} /> Settings
            </button>
            <button
              onClick={() => navigate('/get-started')}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
              style={{
                background: 'var(--color-bg-secondary)',
                color: 'var(--color-text-secondary)',
                border: '1px solid var(--color-border)',
              }}
            >
              <Rocket size={13} /> Get Started
            </button>
          </div>
        </header>

        {/* Live Runtime Status */}
        <section aria-label="Runtime status">
          <h2 className="text-sm font-semibold mb-3" style={{ color: 'var(--color-text)' }}>
            Runtime Status
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div
              className="rounded-xl p-4"
              style={{ background: 'var(--color-surface)', border: '1px solid var(--color-border)' }}
            >
              <div className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
                Backend API
              </div>
              <div className="flex items-center gap-2 mt-1.5 text-sm font-medium" style={{ color: 'var(--color-text)' }}>
                <span className="w-2 h-2 rounded-full" style={{ background: statusColor }} />
                {statusLabel}
              </div>
              <div className="text-xs font-mono mt-1 truncate" style={{ color: 'var(--color-text-tertiary)' }}>
                {getBase() || 'http://127.0.0.1:8000'}
              </div>
            </div>

            <div
              className="rounded-xl p-4"
              style={{ background: 'var(--color-surface)', border: '1px solid var(--color-border)' }}
            >
              <div className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
                Active Model
              </div>
              <div className="flex items-center gap-2 mt-1.5 text-sm font-medium truncate" style={{ color: 'var(--color-text)' }}>
                <Cpu size={14} style={{ color: 'var(--color-accent)' }} />
                <span className="truncate">{selectedModel || serverInfo?.model || 'qwen3.5:2b (default)'}</span>
              </div>
              <div className="text-xs mt-1" style={{ color: 'var(--color-text-tertiary)' }}>
                Local Ollama + cloud fallback
              </div>
            </div>

            <div
              className="rounded-xl p-4"
              style={{ background: 'var(--color-surface)', border: '1px solid var(--color-border)' }}
            >
              <div className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
                License
              </div>
              <div className="flex items-center gap-2 mt-1.5 text-sm font-medium" style={{ color: 'var(--color-text)' }}>
                <Scale size={14} style={{ color: 'var(--color-accent)' }} />
                Apache License 2.0
              </div>
              <div className="text-xs mt-1" style={{ color: 'var(--color-text-tertiary)' }}>
                Python 3.12 · React 19 · Vite 8
              </div>
            </div>
          </div>
        </section>

        {/* Capabilities */}
        <section aria-label="Core capabilities">
          <h2 className="text-sm font-semibold mb-3" style={{ color: 'var(--color-text)' }}>
            Core Capabilities
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {CAPABILITIES.map(({ icon: Icon, title, desc }) => (
              <div
                key={title}
                className="rounded-xl p-4"
                style={{ background: 'var(--color-surface)', border: '1px solid var(--color-border)' }}
              >
                <div className="flex items-center gap-2.5">
                  <div
                    className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0"
                    style={{ background: 'var(--color-accent-subtle)', color: 'var(--color-accent)' }}
                  >
                    <Icon size={16} />
                  </div>
                  <h3 className="text-sm font-medium" style={{ color: 'var(--color-text)' }}>
                    {title}
                  </h3>
                </div>
                <p className="text-xs mt-2.5 leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>
                  {desc}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* Desktop Companions (Piko & Friends) */}
        <section
          aria-label="Desktop companions"
          className="rounded-xl p-5 space-y-4"
          style={{ background: 'var(--color-surface)', border: '1px solid var(--color-border)' }}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold" style={{ color: 'var(--color-text)' }}>
                Desktop Companions (Piko &amp; Friends)
              </h2>
              <p className="text-xs mt-1 leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>
                Always-on-top transparent Electron widgets that track your cursor, react live to Soul&apos;s
                voice states (idle, listening, thinking, speaking, sleeping), and play idle animations after
                15 seconds when your pointer rests.
              </p>
            </div>
            <span
              className="text-xs font-mono px-2.5 py-0.5 rounded-full"
              style={{
                background: 'var(--color-bg-secondary)',
                color: 'var(--color-text-tertiary)',
                border: '1px solid var(--color-border)',
              }}
            >
              128 · 200 · 300 px
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {COMPANIONS.map((c) => (
              <div
                key={c.name}
                className="rounded-lg p-3.5 flex items-center gap-3.5"
                style={{
                  background: 'var(--color-bg-secondary)',
                  border: '1px solid var(--color-border)',
                }}
              >
                <img
                  src={c.image}
                  alt={`${c.name} — ${c.role}`}
                  className="w-14 h-14 rounded-xl object-cover shrink-0"
                  style={{ border: '1px solid var(--color-border)' }}
                />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium" style={{ color: 'var(--color-text)' }}>
                      {c.name}
                    </span>
                    <span className="text-xs shrink-0" style={{ color: 'var(--color-accent)' }}>
                      {c.role}
                    </span>
                  </div>
                  <p className="text-xs mt-1.5 leading-relaxed" style={{ color: 'var(--color-text-tertiary)' }}>
                    Moves: {c.moves}
                  </p>
                </div>
              </div>
            ))}
          </div>

          <div
            className="rounded-lg p-3.5 space-y-1.5"
            style={{
              background: 'var(--color-bg-secondary)',
              border: '1px solid var(--color-border)',
            }}
          >
            <div className="text-xs font-semibold" style={{ color: 'var(--color-text)' }}>
              How to display Piko on screen
            </div>
            <ul className="text-xs space-y-1 leading-relaxed list-disc pl-4" style={{ color: 'var(--color-text-secondary)' }}>
              <li>
                <strong>Desktop app &amp; tray:</strong> Double-click <code className="font-mono">Start Soul.cmd</code> to
                launch Piko automatically; use the system tray menu (<strong>Floating widget</strong> / <strong>Companion</strong>)
                to show, hide, or switch between Piko, Miso, Mochi, Kiki, and the orb.
              </li>
              <li>
                <strong>Terminal CLI:</strong> Run <code className="font-mono">soul companion piko</code> (or{' '}
                <code className="font-mono">/companion piko</code> in <code className="font-mono">Soul Terminal.cmd</code>)
                and check visibility anytime with <code className="font-mono">soul status</code>.
              </li>
              <li>
                <strong>Standalone &amp; preview:</strong> Launch <code className="font-mono">src/ultron/piko/Start.cmd</code>{' '}
                for the standalone Electron widget, or open <code className="font-mono">src/ultron/piko/index.html</code>{' '}
                in any browser to preview all characters, states, and moves.
              </li>
            </ul>
          </div>

          <p className="text-xs leading-relaxed" style={{ color: 'var(--color-text-tertiary)' }}>
            Controls: drag to move, click for a heart / open chat, or right-click to switch characters,
            resize, preview states, or toggle autoplay.
          </p>
        </section>

        {/* Credits & License */}
        <section
          aria-label="Credits and attribution"
          className="rounded-xl p-5 space-y-2.5"
          style={{ background: 'var(--color-surface)', border: '1px solid var(--color-border)' }}
        >
          <h2 className="text-sm font-semibold" style={{ color: 'var(--color-text)' }}>
            Credits &amp; Attribution
          </h2>
          <p className="text-xs leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>
            <strong>Soul AI (ai_soul_v2)</strong> extends <strong>OpenUltron</strong> (copyright 2026 Nitish,{' '}
            <a
              href="https://github.com/codeWithNitish01/OpenUltron"
              target="_blank"
              rel="noreferrer"
              className="underline"
              style={{ color: 'var(--color-accent)' }}
            >
              codeWithNitish01/OpenUltron
            </a>
            ), which is a derivative work based on <strong>OpenJarvis</strong> (
            <a
              href="https://github.com/open-jarvis/OpenJarvis"
              target="_blank"
              rel="noreferrer"
              className="underline"
              style={{ color: 'var(--color-accent)' }}
            >
              open-jarvis/OpenJarvis
            </a>
            , Stanford University — Hazy Research and the Scaling Intelligence Lab) under the Apache License, Version 2.0.
          </p>
          <p className="text-xs leading-relaxed" style={{ color: 'var(--color-text-tertiary)' }}>
            Third-party components retain their original licenses: three.js (MIT), Lee Perry-Smith head scan (CC BY 3.0),
            WeSpeaker ResNet34 VoxCeleb speaker model (CC BY 4.0), and Google MediaPipe Tasks Vision (Apache 2.0).
            See <code className="font-mono">LICENSE</code> and <code className="font-mono">NOTICE</code> in the repository.
          </p>
        </section>
      </div>
    </div>
  );
}
