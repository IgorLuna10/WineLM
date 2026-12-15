import type { FinalResponse } from '../api/client';
import { getWineTheme } from '../design/theme';

/**
 * Generates a 1080x1350 branded WineLM share card PNG via Canvas (F14, §7).
 * Zero personal data on the card; includes "Enjoy responsibly." footer (§11.4).
 */
export async function renderShareCardBlob(result: FinalResponse): Promise<Blob> {
  const { summary, drinking_guide, tasting_notes } = result;
  const theme = getWineTheme(summary.wine_type);

  const W = 1080;
  const H = 1350;
  const canvas = document.createElement('canvas');
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Canvas unavailable');

  // Background gradient
  const grad = ctx.createLinearGradient(0, 0, W, H);
  grad.addColorStop(0, theme.from);
  grad.addColorStop(0.55, theme.to);
  grad.addColorStop(1, '#0D090C');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);

  // Outer card border
  ctx.strokeStyle = 'rgba(255,255,255,0.12)';
  ctx.lineWidth = 3;
  ctx.strokeRect(48, 48, W - 96, H - 96);

  // Brand mark
  ctx.fillStyle = '#F2DDAA';
  ctx.font = '600 28px Inter, system-ui, sans-serif';
  ctx.fillText('WINELM · FACTUAL SOMMELIER', 96, 130);

  // Headline (wrapped up to 3 lines)
  ctx.fillStyle = '#F6EFEA';
  ctx.font = '700 64px Georgia, serif';
  const words = (summary.headline || 'WineLM Bottle').split(' ');
  const lines: string[] = [];
  let cur = '';
  for (const w of words) {
    const next = cur ? `${cur} ${w}` : w;
    if (ctx.measureText(next).width > W - 192 && cur) {
      lines.push(cur);
      cur = w;
    } else {
      cur = next;
    }
  }
  if (cur) lines.push(cur);
  lines.slice(0, 3).forEach((line, idx) => {
    ctx.fillText(line, 96, 250 + idx * 78);
  });

  // Meta subtitle
  const metaText = [
    summary.vintage ? `Vintage ${summary.vintage}` : null,
    summary.appellation,
    summary.country,
  ]
    .filter(Boolean)
    .join('  •  ');
  ctx.fillStyle = '#E4D7DC';
  ctx.font = '500 32px Inter, system-ui, sans-serif';
  ctx.fillText(metaText || 'Scanned with WineLM', 96, 510);

  if (summary.vibe_tag) {
    ctx.fillStyle = theme.accent;
    ctx.font = '600 30px Inter, system-ui, sans-serif';
    ctx.fillText(summary.vibe_tag, 96, 575);
  }

  // Three Stat Tiles
  const tiles = [
    {
      label: 'SERVE TEMP',
      value: drinking_guide?.temperature?.display_c ?? '—',
    },
    {
      label: 'DRINK WINDOW',
      value: drinking_guide?.drink_window?.window_years ?? 'Ready now',
    },
    {
      label: 'DECANT',
      value: drinking_guide?.decanting?.recommended
        ? `${drinking_guide.decanting.duration_minutes ?? 30} min`
        : 'Not required',
    },
  ];

  tiles.forEach((tile, idx) => {
    const x = 96 + idx * 304;
    const y = 660;
    ctx.fillStyle = 'rgba(21, 14, 18, 0.72)';
    ctx.fillRect(x, y, 280, 190);
    ctx.strokeStyle = 'rgba(255,255,255,0.12)';
    ctx.lineWidth = 2;
    ctx.strokeRect(x, y, 280, 190);

    ctx.fillStyle = '#B9A9AD';
    ctx.font = '700 20px Inter, system-ui, sans-serif';
    ctx.fillText(tile.label, x + 24, y + 54);

    ctx.fillStyle = '#F6EFEA';
    ctx.font = '700 36px Inter, system-ui, sans-serif';
    ctx.fillText(tile.value.slice(0, 14), x + 24, y + 126);
  });

  // Structure summary
  if (tasting_notes?.structure) {
    const s = tasting_notes.structure;
    const line = [
      `Acidity ${s.acidity}/5`,
      s.tannin != null ? `Tannins ${s.tannin}/5` : null,
      `Body ${s.body}/5`,
      `Sweetness ${s.sweetness}/5`,
    ]
      .filter(Boolean)
      .join('   ·   ');
    ctx.fillStyle = '#F6EFEA';
    ctx.font = '600 28px Inter, system-ui, sans-serif';
    ctx.fillText(line, 96, 955);
  }

  // Grapes
  if (summary.grapes && summary.grapes.length > 0) {
    ctx.fillStyle = '#B9A9AD';
    ctx.font = '500 28px Inter, system-ui, sans-serif';
    ctx.fillText(`Grapes: ${summary.grapes.slice(0, 4).join(', ')}`, 96, 1025);
  }

  // Footer (§11.4)
  ctx.fillStyle = '#B9A9AD';
  ctx.font = '500 24px Inter, system-ui, sans-serif';
  ctx.fillText('WineLM — Serve it right. Drink it at its best.   ·   Enjoy responsibly.', 96, H - 96);

  return await new Promise<Blob>((resolve, reject) => {
    canvas.toBlob(
      (b) => (b ? resolve(b) : reject(new Error('Failed to render share card'))),
      'image/png'
    );
  });
}

export async function shareWineCard(result: FinalResponse): Promise<'shared' | 'downloaded'> {
  const blob = await renderShareCardBlob(result);
  const file = new File([blob], 'winelm-card.png', { type: 'image/png' });

  if (typeof navigator !== 'undefined' && typeof navigator.share === 'function') {
    try {
      const canShareFiles = typeof navigator.canShare === 'function' && navigator.canShare({ files: [file] });
      if (canShareFiles) {
        await navigator.share({
          title: result.summary.headline,
          text: `${result.summary.headline} — scanned with WineLM`,
          files: [file],
        });
        return 'shared';
      }
      await navigator.share({
        title: result.summary.headline,
        text: `${result.summary.headline} (${result.drinking_guide?.temperature?.display_c ?? ''}) — scanned with WineLM`,
      });
      return 'shared';
    } catch {
      // User cancelled or fallback to download
    }
  }

  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'winelm-card.png';
  a.click();
  URL.revokeObjectURL(url);
  return 'downloaded';
}
