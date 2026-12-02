import React, { useEffect, useState } from 'react';
import { Volume2, ShieldCheck, AlertTriangle, Music, Play, Square } from 'lucide-react';

export interface BgSoundSettings {
  enabled: boolean;
  mode: 'auto' | 'choose' | 'nature_only' | 'vocals_only';
  selected_track_id?: string | null;
  volume_db: number;
  ducking_db: number;
}

export const DEFAULT_BG_SOUND_SETTINGS: BgSoundSettings = {
  enabled: true,
  mode: 'auto',
  selected_track_id: null,
  volume_db: -29,
  ducking_db: 7,
};

interface Track {
  id: string;
  title: string;
  category: string;
  mood: string;
  license: string;
  source: string;
  halal_ok: boolean;
}

interface Props {
  settings: BgSoundSettings;
  onChange: (next: BgSoundSettings) => void;
}

export const BackgroundSoundPanel: React.FC<Props> = ({ settings, onChange }) => {
  const [tracks, setTracks] = useState<Track[]>([]);
  const [filterCat, setFilterCat] = useState<string>('all');
  const [error, setError] = useState<string>('');

  const fetchTracks = async () => {
    try {
      const res = await fetch('/api/bg-sounds');
      if (!res.ok) throw new Error('Failed to load background sound library');
      const data = await res.json();
      setTracks(data.tracks || []);
    } catch (e: any) {
      setError(e?.message || 'Error loading tracks');
    }
  };

  useEffect(() => {
    fetchTracks();
  }, []);

  const toggleHalal = async (trackId: string, nextVal: boolean) => {
    try {
      const res = await fetch(`/api/bg-sounds/${trackId}/halal-check`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ halal_ok: nextVal }),
      });
      if (res.ok) fetchTracks();
    } catch {
      // ignore
    }
  };

  const filtered = tracks.filter((t) => filterCat === 'all' || t.category === filterCat);

  return (
    <div className="bg-zinc-900/80 border border-zinc-800 rounded-xl p-4 space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-zinc-100 flex items-center gap-2">
          <Volume2 className="w-4 h-4 text-emerald-400" />
          Background Sound (Halal-Only Whitelist)
        </h3>
        <label className="flex items-center gap-2 text-xs text-zinc-200 cursor-pointer">
          <input
            type="checkbox"
            checked={settings.enabled}
            onChange={(e) => onChange({ ...settings, enabled: e.target.checked })}
            className="accent-emerald-400"
          />
          {settings.enabled ? 'ON' : 'OFF'}
        </label>
      </div>

      {error && <div className="text-xs text-red-400 bg-red-950/40 p-2 rounded">{error}</div>}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div>
          <label className="block text-xs text-zinc-400 mb-1">Selection Mode</label>
          <select
            value={settings.mode}
            onChange={(e) => onChange({ ...settings, mode: e.target.value as BgSoundSettings['mode'] })}
            className="w-full bg-zinc-950 border border-zinc-700 rounded-lg px-2.5 py-1.5 text-xs text-zinc-100"
          >
            <option value="auto">Auto by Mood (Recommended)</option>
            <option value="nature_only">Nature Ambience Only</option>
            <option value="vocals_only">Vocals-Only / Duff / Pad</option>
            <option value="choose">Choose Specific Track</option>
          </select>
        </div>

        <div>
          <label className="block text-xs text-zinc-400 mb-1">
            Background Level: <span className="text-emerald-400 font-semibold">{settings.volume_db} dB</span>
            <span className="text-[10px] text-zinc-500 ml-1">(Default: -29 dB, Very Low)</span>
          </label>
          <input
            type="range"
            min={-45}
            max={-18}
            step={1}
            value={settings.volume_db}
            onChange={(e) => onChange({ ...settings, volume_db: Number(e.target.value) })}
            className="w-full accent-emerald-400"
          />
        </div>
      </div>

      {/* Library Browser */}
      <div className="border-t border-zinc-800 pt-3 space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-zinc-300 flex items-center gap-1.5">
            <Music className="w-3.5 h-3.5 text-emerald-400" />
            Halal-Verified Library ({filtered.length})
          </span>
          <select
            value={filterCat}
            onChange={(e) => setFilterCat(e.target.value)}
            className="bg-zinc-950 border border-zinc-700 rounded px-2 py-0.5 text-[11px] text-zinc-200"
          >
            <option value="all">All Categories</option>
            <option value="nature">Nature</option>
            <option value="vocals-only">Vocals-Only</option>
            <option value="duff">Duff</option>
            <option value="pad">Atmospheric Pad</option>
          </select>
        </div>

        <div className="max-h-40 overflow-y-auto space-y-1.5 pr-1">
          {filtered.map((t) => (
            <div
              key={t.id}
              onClick={() => t.halal_ok && onChange({ ...settings, mode: 'choose', selected_track_id: t.id })}
              className={`flex items-center justify-between p-2 rounded-lg border text-xs cursor-pointer ${
                settings.selected_track_id === t.id
                  ? 'bg-emerald-950/40 border-emerald-500/60'
                  : 'bg-zinc-950/60 border-zinc-800 hover:border-zinc-700'
              }`}
            >
              <div>
                <div className="font-medium text-zinc-200">{t.title}</div>
                <div className="text-[10px] text-zinc-400">
                  {t.category} • {t.mood} • {t.license}
                </div>
              </div>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  toggleHalal(t.id, !t.halal_ok);
                }}
                className={`px-2 py-0.5 rounded text-[10px] font-medium flex items-center gap-1 ${
                  t.halal_ok
                    ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
                    : 'bg-amber-500/20 text-amber-300 border border-amber-500/40'
                }`}
              >
                {t.halal_ok ? <ShieldCheck className="w-3 h-3" /> : <AlertTriangle className="w-3 h-3" />}
                {t.halal_ok ? 'halal_ok' : 'Unverified'}
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
