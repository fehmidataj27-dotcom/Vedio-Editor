import React, { useState, useEffect, useRef } from 'react';
import {
  Play, Search, User, Check, Mic, Star, Plus, Sliders,
  AlertTriangle, Sparkles, Bookmark, Trash2, Volume2, RefreshCw
} from 'lucide-react';
import { VoiceItem } from '../types';
import { api, API_BASE } from '../services/api';

export interface VoiceSettingsState {
  voice_id: string;
  model_id: string;
  stability: number;
  similarity: number;
  style: number;
  speed: number;
  pause_ms: number;
}

interface VoicePreset {
  name: string;
  settings: VoiceSettingsState;
}

interface VoiceLibraryProps {
  currentVoice: string;
  onSelectVoice: (voiceId: string) => void;
  scriptText?: string;
  voiceSettings?: VoiceSettingsState;
  onChangeVoiceSettings?: (s: VoiceSettingsState) => void;
  onRegenerateAll?: () => void;
  regenerating?: boolean;
}

const DEFAULT_SETTINGS: VoiceSettingsState = {
  voice_id: 'en-US-ChristopherNeural',
  model_id: 'eleven_multilingual_v2',
  stability: 0.5,
  similarity: 0.75,
  style: 0.0,
  speed: 1.0,
  pause_ms: 0,
};

const SPEED_PRESETS = [
  { label: 'Slow', val: 0.85 },
  { label: 'Normal', val: 1.0 },
  { label: 'Fast', val: 1.15 },
  { label: 'Very Fast', val: 1.3 },
];

export const VoiceLibrary: React.FC<VoiceLibraryProps> = ({
  currentVoice,
  onSelectVoice,
  scriptText = '',
  voiceSettings,
  onChangeVoiceSettings,
  onRegenerateAll,
  regenerating = false,
}) => {
  const [voices, setVoices] = useState<VoiceItem[]>([]);
  const [models, setModels] = useState<{ id: string; name: string; note: string }[]>([]);
  const [quota, setQuota] = useState<{ connected: boolean; remaining_characters?: number; character_limit?: number; error?: string } | null>(null);
  const [search, setSearch] = useState('');
  const [genderFilter, setGenderFilter] = useState('all');
  const [accentFilter, setAccentFilter] = useState('all');
  const [langFilter, setLangFilter] = useState('all');
  const [favorites, setFavorites] = useState<string[]>(() => {
    try { return JSON.parse(localStorage.getItem('autocut_fav_voices') || '[]'); } catch { return []; }
  });
  const [customVoices, setCustomVoices] = useState<VoiceItem[]>(() => {
    try { return JSON.parse(localStorage.getItem('autocut_custom_voices') || '[]'); } catch { return []; }
  });
  const [presets, setPresets] = useState<VoicePreset[]>(() => {
    try { return JSON.parse(localStorage.getItem('autocut_voice_presets') || '[]'); } catch { return []; }
  });

  const [newVoiceId, setNewVoiceId] = useState('');
  const [newVoiceName, setNewVoiceName] = useState('');
  const [addingVoice, setAddingVoice] = useState(false);
  const [addError, setAddError] = useState('');

  const [presetName, setPresetName] = useState('');
  const [previewLoading, setPreviewLoading] = useState<string | null>(null);
  const [estimate, setEstimate] = useState<{ characters: number; words: number } | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const settings = voiceSettings || { ...DEFAULT_SETTINGS, voice_id: currentVoice };
  const updateSettings = (patch: Partial<VoiceSettingsState>) => {
    const next = { ...settings, ...patch };
    if (patch.voice_id) onSelectVoice(patch.voice_id);
    onChangeVoiceSettings?.(next);
  };

  useEffect(() => {
    fetchVoices();
    fetchStatus();
  }, []);

  useEffect(() => {
    if (!scriptText.trim()) {
      setEstimate({ characters: 0, words: 0 });
      return;
    }
    const clean = scriptText.replace(/\[[^\]]+\]\s*:\s*/g, '').trim();
    setEstimate({ characters: clean.length, words: clean ? clean.split(/\s+/).length : 0 });
  }, [scriptText]);

  const fetchVoices = async () => {
    try {
      const res = await api.get('/voices');
      setVoices(res.data || []);
    } catch (e) {
      console.error(e);
    }
  };

  const fetchStatus = async () => {
    try {
      const res = await api.get('/elevenlabs/status');
      setQuota(res.data);
      if (res.data?.models) setModels(res.data.models);
    } catch (e) {
      console.error(e);
    }
  };

  const toggleFavorite = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    const next = favorites.includes(id) ? favorites.filter((f) => f !== id) : [...favorites, id];
    setFavorites(next);
    localStorage.setItem('autocut_fav_voices', JSON.stringify(next));
  };

  const handleAddVoiceById = async () => {
    if (!newVoiceId.trim()) return;
    setAddingVoice(true);
    setAddError('');
    try {
      const res = await api.post('/elevenlabs/add-voice', {
        voice_id: newVoiceId.trim(),
        name: newVoiceName.trim(),
      });
      const added: VoiceItem = res.data;
      const next = [added, ...customVoices.filter((v) => v.voice_id !== added.voice_id)];
      setCustomVoices(next);
      localStorage.setItem('autocut_custom_voices', JSON.stringify(next));
      updateSettings({ voice_id: added.voice_id });
      setNewVoiceId('');
      setNewVoiceName('');
    } catch (e: any) {
      setAddError(e?.response?.data?.detail || 'Failed to add voice ID');
    } finally {
      setAddingVoice(false);
    }
  };

  const playAudioUrl = (url: string) => {
    if (audioRef.current) {
      audioRef.current.pause();
    }
    const fullUrl = url.startsWith('http') ? url : `${API_BASE.replace('/api', '')}${url}`;
    const audio = new Audio(fullUrl);
    audioRef.current = audio;
    audio.play().catch((err) => console.error('Audio play failed:', err));
  };

  const handlePreviewVoice = async (v: VoiceItem, e: React.MouseEvent) => {
    e.stopPropagation();
    if (v.preview_url) {
      playAudioUrl(v.preview_url);
      return;
    }
    setPreviewLoading(v.voice_id);
    try {
      const res = await api.post('/voices/preview', {
        voice_id: v.voice_id,
        model_id: settings.model_id,
        speed: settings.speed,
        stability: settings.stability,
        similarity: settings.similarity,
        style: settings.style,
      });
      if (res.data?.url) playAudioUrl(res.data.url);
    } finally {
      setPreviewLoading(null);
    }
  };

  const handlePreview10s = async () => {
    const lines = scriptText
      .split(/[.!?\n]+/)
      .map((s) => s.trim())
      .filter(Boolean)
      .slice(0, 2)
      .join('. ');
    const sample = lines || 'This is a live 10-second preview of your selected voice, model, and speed settings.';
    setPreviewLoading('sample');
    try {
      const res = await api.post('/voices/preview', {
        voice_id: settings.voice_id,
        text: sample,
        model_id: settings.model_id,
        speed: settings.speed,
        stability: settings.stability,
        similarity: settings.similarity,
        style: settings.style,
      });
      if (res.data?.url) playAudioUrl(res.data.url);
    } finally {
      setPreviewLoading(null);
    }
  };

  const savePreset = () => {
    if (!presetName.trim()) return;
    const next = [
      { name: presetName.trim(), settings },
      ...presets.filter((p) => p.name !== presetName.trim()),
    ];
    setPresets(next);
    localStorage.setItem('autocut_voice_presets', JSON.stringify(next));
    setPresetName('');
  };

  const deletePreset = (name: string) => {
    const next = presets.filter((p) => p.name !== name);
    setPresets(next);
    localStorage.setItem('autocut_voice_presets', JSON.stringify(next));
  };

  const allVoices = [...customVoices, ...voices.filter((v) => !customVoices.some((c) => c.voice_id === v.voice_id))];
  const uniqueAccents = Array.from(new Set(allVoices.map((v) => v.accent).filter(Boolean)));
  const uniqueLangs = Array.from(new Set(allVoices.map((v) => (v as any).language || 'en').filter(Boolean)));

  const filteredVoices = allVoices
    .filter((v) => {
      const q = search.toLowerCase();
      const matchesSearch =
        v.name.toLowerCase().includes(q) ||
        (v.accent || '').toLowerCase().includes(q) ||
        (v.category || '').toLowerCase().includes(q);
      const matchesGender = genderFilter === 'all' || (v.gender || '').toLowerCase() === genderFilter;
      const matchesAccent = accentFilter === 'all' || (v.accent || '').toLowerCase() === accentFilter.toLowerCase();
      const matchesLang = langFilter === 'all' || ((v as any).language || 'en').toLowerCase() === langFilter.toLowerCase();
      return matchesSearch && matchesGender && matchesAccent && matchesLang;
    })
    .sort((a, b) => {
      const af = favorites.includes(a.voice_id) ? 0 : 1;
      const bf = favorites.includes(b.voice_id) ? 0 : 1;
      return af - bf;
    });

  const outsideNaturalRange = settings.speed < 0.7 || settings.speed > 1.2;

  return (
    <div className="flex flex-col h-full bg-studio-panel border-r border-studio-border p-4 space-y-3 overflow-y-auto">
      {/* Header + Quota */}
      <div className="flex justify-between items-center pb-2 border-b border-studio-border">
        <div className="flex items-center space-x-2">
          <Mic className="w-4 h-4 text-indigo-400" />
          <h3 className="text-xs font-bold text-white uppercase tracking-wider">Voice & Speed</h3>
        </div>
        {quota?.connected ? (
          <span className="text-[10px] px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
            EL: {quota.remaining_characters?.toLocaleString()} chars left
          </span>
        ) : (
          <span className="text-[10px] px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30">
            Edge-TTS / No EL Key
          </span>
        )}
      </div>

      {/* Cost Estimate */}
      {estimate && estimate.characters > 0 && (
        <div className="text-[11px] bg-studio-surface border border-studio-border rounded-lg px-3 py-1.5 flex justify-between text-gray-300">
          <span>Est. Usage: <strong className="text-white">{estimate.characters.toLocaleString()}</strong> chars</span>
          <span>{estimate.words} words</span>
        </div>
      )}

      {/* Model Selector */}
      <div className="space-y-1">
        <label className="text-[10px] uppercase tracking-wider text-gray-400 font-semibold">ElevenLabs Model</label>
        <select
          value={settings.model_id}
          onChange={(e) => updateSettings({ model_id: e.target.value })}
          className="w-full bg-studio-surface border border-studio-border rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-indigo-500"
        >
          {(models.length ? models : [
            { id: 'eleven_multilingual_v2', name: 'Multilingual v2 (Best Quality)', note: '29 languages' },
            { id: 'eleven_turbo_v2_5', name: 'Turbo v2.5 (Faster / Cheaper)', note: '32 languages' },
            { id: 'eleven_flash_v2_5', name: 'Flash v2.5 (Fastest)', note: '32 languages' },
          ]).map((m) => (
            <option key={m.id} value={m.id}>{m.name}</option>
          ))}
        </select>
        <p className="text-[10px] text-gray-400">
          {models.find((m) => m.id === settings.model_id)?.note || '29 languages incl. English, Urdu, Hindi'}
        </p>
      </div>

      {/* Speed Control */}
      <div className="bg-studio-surface border border-studio-border rounded-lg p-3 space-y-2">
        <div className="flex justify-between items-center">
          <span className="text-xs font-semibold text-white flex items-center gap-1.5">
            <Sliders className="w-3.5 h-3.5 text-indigo-400" /> Voice Speed
          </span>
          <span className="text-xs font-mono text-indigo-300">{settings.speed.toFixed(2)}x</span>
        </div>
        <input
          type="range"
          min={0.5}
          max={2.0}
          step={0.05}
          value={settings.speed}
          onChange={(e) => updateSettings({ speed: parseFloat(e.target.value) })}
          className="w-full accent-indigo-500"
        />
        <div className="flex gap-1">
          {SPEED_PRESETS.map((p) => (
            <button
              key={p.label}
              onClick={() => updateSettings({ speed: p.val })}
              className={`flex-1 py-1 rounded text-[10px] font-medium border transition ${
                Math.abs(settings.speed - p.val) < 0.01
                  ? 'bg-indigo-600 border-indigo-500 text-white'
                  : 'bg-studio-card border-studio-border text-gray-300 hover:border-gray-500'
              }`}
            >
              {p.label} ({p.val}x)
            </button>
          ))}
        </div>
        {outsideNaturalRange && (
          <div className="flex items-center gap-1.5 text-[10px] text-amber-300 bg-amber-500/10 border border-amber-500/30 rounded px-2 py-1">
            <AlertTriangle className="w-3 h-3 shrink-0" />
            <span>Outside natural range (0.7x–1.2x) — quality may drop</span>
          </div>
        )}

        {/* Pause between chunks */}
        <div className="pt-1 border-t border-studio-border/60">
          <div className="flex justify-between text-[11px] text-gray-300">
            <span>Extra Pause Between Chunks</span>
            <span className="font-mono">{settings.pause_ms} ms</span>
          </div>
          <input
            type="range"
            min={0}
            max={800}
            step={50}
            value={settings.pause_ms}
            onChange={(e) => updateSettings({ pause_ms: parseInt(e.target.value, 10) })}
            className="w-full accent-indigo-500"
          />
        </div>

        {/* Live Preview & Regenerate */}
        <div className="flex gap-2 pt-1">
          <button
            onClick={handlePreview10s}
            disabled={previewLoading === 'sample'}
            className="flex-1 flex items-center justify-center gap-1.5 py-1.5 rounded-lg bg-indigo-600/30 hover:bg-indigo-600/50 border border-indigo-500/40 text-xs text-white transition"
          >
            <Volume2 className="w-3.5 h-3.5" />
            {previewLoading === 'sample' ? 'Generating...' : 'Test with my script'}
          </button>
          {onRegenerateAll && (
            <button
              onClick={onRegenerateAll}
              disabled={regenerating}
              className="flex items-center justify-center gap-1 px-2.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs text-white font-medium transition"
              title="Apply new voice/speed to existing project"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${regenerating ? 'animate-spin' : ''}`} />
              Change Voice
            </button>
          )}
        </div>
      </div>

      {/* Voice Presets */}
      <div className="bg-studio-surface border border-studio-border rounded-lg p-2.5 space-y-2">
        <div className="flex items-center justify-between text-[11px] font-semibold text-gray-300">
          <span className="flex items-center gap-1"><Bookmark className="w-3 h-3 text-indigo-400" /> Voice Presets</span>
        </div>
        <div className="flex gap-1.5">
          <input
            type="text"
            value={presetName}
            onChange={(e) => setPresetName(e.target.value)}
            placeholder="Preset name..."
            className="flex-1 bg-studio-card border border-studio-border rounded px-2 py-1 text-xs text-white focus:outline-none"
          />
          <button
            onClick={savePreset}
            className="px-2.5 py-1 rounded bg-indigo-600 hover:bg-indigo-500 text-xs text-white font-medium"
          >
            Save
          </button>
        </div>
        {presets.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {presets.map((p) => (
              <div key={p.name} className="flex items-center gap-1 bg-studio-card border border-studio-border rounded px-2 py-0.5 text-[10px] text-gray-200">
                <button onClick={() => updateSettings(p.settings)} className="hover:text-indigo-300 font-medium">
                  {p.name} ({p.settings.speed}x)
                </button>
                <button onClick={() => deletePreset(p.name)} className="text-gray-500 hover:text-red-400">
                  <Trash2 className="w-2.5 h-2.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Add Voice by ID */}
      <div className="bg-studio-surface border border-studio-border rounded-lg p-2.5 space-y-1.5">
        <label className="text-[10px] uppercase tracking-wider text-gray-400 font-semibold">Add Voice by ElevenLabs ID</label>
        <div className="flex gap-1.5">
          <input
            type="text"
            value={newVoiceId}
            onChange={(e) => setNewVoiceId(e.target.value)}
            placeholder="Paste Voice ID..."
            className="flex-1 bg-studio-card border border-studio-border rounded px-2 py-1 text-xs text-white focus:outline-none"
          />
          <input
            type="text"
            value={newVoiceName}
            onChange={(e) => setNewVoiceName(e.target.value)}
            placeholder="Name (opt)"
            className="w-24 bg-studio-card border border-studio-border rounded px-2 py-1 text-xs text-white focus:outline-none"
          />
          <button
            onClick={handleAddVoiceById}
            disabled={addingVoice}
            className="px-2 py-1 rounded bg-indigo-600 hover:bg-indigo-500 text-xs text-white"
          >
            <Plus className="w-3.5 h-3.5" />
          </button>
        </div>
        {addError && <p className="text-[10px] text-red-400">{addError}</p>}
      </div>

      {/* Search & Filters */}
      <div className="space-y-1.5">
        <div className="relative">
          <Search className="absolute left-2.5 top-2 w-3.5 h-3.5 text-gray-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search voice, accent, category..."
            className="w-full bg-studio-surface border border-studio-border rounded-lg pl-8 pr-3 py-1.5 text-xs text-white focus:outline-none focus:border-indigo-500"
          />
        </div>
        <div className="grid grid-cols-3 gap-1.5">
          <select value={genderFilter} onChange={(e) => setGenderFilter(e.target.value)} className="bg-studio-surface border border-studio-border rounded px-1.5 py-1 text-[11px] text-white">
            <option value="all">All Genders</option>
            <option value="male">Male</option>
            <option value="female">Female</option>
          </select>
          <select value={accentFilter} onChange={(e) => setAccentFilter(e.target.value)} className="bg-studio-surface border border-studio-border rounded px-1.5 py-1 text-[11px] text-white">
            <option value="all">All Accents</option>
            {uniqueAccents.map((a) => <option key={a} value={a}>{a}</option>)}
          </select>
          <select value={langFilter} onChange={(e) => setLangFilter(e.target.value)} className="bg-studio-surface border border-studio-border rounded px-1.5 py-1 text-[11px] text-white">
            <option value="all">All Langs</option>
            {uniqueLangs.map((l) => <option key={l} value={l}>{l}</option>)}
          </select>
        </div>
      </div>

      {/* Voice List */}
      <div className="flex-1 space-y-1.5 min-h-[200px]">
        {filteredVoices.map((v) => {
          const isSelected = v.voice_id === settings.voice_id;
          const isFav = favorites.includes(v.voice_id);
          return (
            <div
              key={v.voice_id}
              onClick={() => updateSettings({ voice_id: v.voice_id })}
              className={`p-2.5 rounded-lg border cursor-pointer transition flex items-center justify-between ${
                isSelected
                  ? 'bg-indigo-600/20 border-indigo-500 text-white'
                  : 'bg-studio-surface border-studio-border hover:border-gray-500 text-gray-300'
              }`}
            >
              <div className="flex items-center space-x-2.5 min-w-0">
                <button
                  onClick={(e) => toggleFavorite(v.voice_id, e)}
                  className={`shrink-0 ${isFav ? 'text-amber-400' : 'text-gray-500 hover:text-amber-300'}`}
                  title="Pin favorite"
                >
                  <Star className="w-3.5 h-3.5" fill={isFav ? 'currentColor' : 'none'} />
                </button>
                <div className="min-w-0">
                  <h4 className="text-xs font-bold text-white truncate">{v.name}</h4>
                  <div className="flex items-center flex-wrap gap-1.5 text-[10px] text-gray-400 mt-0.5">
                    <span>{v.gender}</span>
                    <span>•</span>
                    <span>{v.accent}</span>
                    <span className="px-1 py-0.2 rounded bg-studio-card text-gray-300">{v.category}</span>
                  </div>
                </div>
              </div>
              <div className="flex items-center gap-1.5 shrink-0">
                <button
                  onClick={(e) => handlePreviewVoice(v, e)}
                  className="p-1.5 rounded-full bg-studio-card hover:bg-indigo-600 text-white transition"
                  title="Preview voice"
                >
                  {previewLoading === v.voice_id ? <Sparkles className="w-3 h-3 animate-spin" /> : <Play className="w-3 h-3" />}
                </button>
                {isSelected && <Check className="w-4 h-4 text-indigo-400" />}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
