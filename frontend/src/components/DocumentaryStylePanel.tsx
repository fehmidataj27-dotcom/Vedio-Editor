import React, { useState, useEffect } from 'react';
import { DocumentarySettings } from '../types';
import { Film, Type, Sparkles, Save, Trash2 } from 'lucide-react';

interface Props {
  settings: DocumentarySettings;
  onChange: (next: DocumentarySettings) => void;
}

export const DEFAULT_DOC_SETTINGS: DocumentarySettings = {
  frame_style: 'vintage_print',
  photo_animation: 'medium',
  film_grain: true,
  vignette: true,
  light_leak: false,
  colorize: false,
  box_color: '#FFD400',
  box_text_color: '#000000',
  font_family: 'auto',
  typing_speed: 30,
  typing_sound: true,
  box_density: 'medium',
  box_placement: 'lower_third',
};

const PRESET_STORAGE_KEY = 'autocut_doc_style_presets_v1';

export const DocumentaryStylePanel: React.FC<Props> = ({ settings, onChange }) => {
  const [presets, setPresets] = useState<Record<string, DocumentarySettings>>({});
  const [presetName, setPresetName] = useState('');

  useEffect(() => {
    try {
      const raw = localStorage.getItem(PRESET_STORAGE_KEY);
      if (raw) setPresets(JSON.parse(raw));
    } catch {
      // ignore
    }
  }, []);

  const savePreset = () => {
    const name = presetName.trim();
    if (!name) return;
    const next = { ...presets, [name]: settings };
    setPresets(next);
    localStorage.setItem(PRESET_STORAGE_KEY, JSON.stringify(next));
    setPresetName('');
  };

  const deletePreset = (name: string) => {
    const next = { ...presets };
    delete next[name];
    setPresets(next);
    localStorage.setItem(PRESET_STORAGE_KEY, JSON.stringify(next));
  };

  return (
    <div className="bg-zinc-900/80 border border-zinc-800 rounded-xl p-4 space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-zinc-100 flex items-center gap-2">
          <Film className="w-4 h-4 text-amber-400" />
          Documentary Style &amp; Yellow Box Controls
        </h3>
        <span className="text-[11px] text-zinc-400">2x Crisp Anti-Aliased + Urdu RTL</span>
      </div>

      {/* Photo Frame & Animation */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div>
          <label className="block text-xs text-zinc-400 mb-1">Photo Frame Style</label>
          <select
            value={settings.frame_style}
            onChange={(e) => onChange({ ...settings, frame_style: e.target.value as DocumentarySettings['frame_style'] })}
            className="w-full bg-zinc-950 border border-zinc-700 rounded-lg px-2.5 py-1.5 text-xs text-zinc-100"
          >
            <option value="vintage_print">Vintage Print (Default)</option>
            <option value="thin_white">Thin White Border</option>
            <option value="old_paper">Old Paper Texture</option>
            <option value="polaroid">Polaroid</option>
            <option value="torn_paper">Torn Paper Edge</option>
            <option value="thin_outline">Simple Thin Outline</option>
          </select>
        </div>

        <div>
          <label className="block text-xs text-zinc-400 mb-1">Photo Animation Intensity</label>
          <select
            value={settings.photo_animation}
            onChange={(e) => onChange({ ...settings, photo_animation: e.target.value as DocumentarySettings['photo_animation'] })}
            className="w-full bg-zinc-950 border border-zinc-700 rounded-lg px-2.5 py-1.5 text-xs text-zinc-100"
          >
            <option value="subtle">Subtle (Slow Push-in)</option>
            <option value="medium">Medium (Documentary Standard)</option>
            <option value="dynamic">Dynamic (Ken Burns + Drift)</option>
          </select>
        </div>
      </div>

      {/* Photo Effects Toggles */}
      <div className="flex flex-wrap gap-3 text-xs text-zinc-300">
        <label className="flex items-center gap-1.5 cursor-pointer">
          <input
            type="checkbox"
            checked={settings.film_grain}
            onChange={(e) => onChange({ ...settings, film_grain: e.target.checked })}
            className="accent-amber-400"
          />
          Archival Film Grain
        </label>
        <label className="flex items-center gap-1.5 cursor-pointer">
          <input
            type="checkbox"
            checked={settings.vignette}
            onChange={(e) => onChange({ ...settings, vignette: e.target.checked })}
            className="accent-amber-400"
          />
          Soft Vignette
        </label>
        <label className="flex items-center gap-1.5 cursor-pointer">
          <input
            type="checkbox"
            checked={settings.light_leak}
            onChange={(e) => onChange({ ...settings, light_leak: e.target.checked })}
            className="accent-amber-400"
          />
          Gentle Light Leak
        </label>
      </div>

      {/* Yellow Box + Typewriter Controls */}
      <div className="border-t border-zinc-800 pt-3 space-y-3">
        <div className="flex items-center gap-2 text-xs font-medium text-zinc-200">
          <Type className="w-3.5 h-3.5 text-yellow-400" />
          Yellow Box &amp; Typewriter Settings
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div>
            <label className="block text-[11px] text-zinc-400 mb-1">Box Color</label>
            <div className="flex items-center gap-2">
              <input
                type="color"
                value={settings.box_color}
                onChange={(e) => onChange({ ...settings, box_color: e.target.value })}
                className="w-8 h-7 rounded bg-transparent border border-zinc-700 cursor-pointer"
              />
              <span className="text-[11px] text-zinc-300 font-mono">{settings.box_color}</span>
            </div>
          </div>

          <div>
            <label className="block text-[11px] text-zinc-400 mb-1">Font</label>
            <select
              value={settings.font_family}
              onChange={(e) => onChange({ ...settings, font_family: e.target.value })}
              className="w-full bg-zinc-950 border border-zinc-700 rounded-lg px-2 py-1 text-xs text-zinc-100"
            >
              <option value="auto">Auto (Arial / Nastaliq)</option>
              <option value="Arial">Arial (Clean Sans)</option>
              <option value="Noto Nastaliq Urdu">Noto Nastaliq Urdu</option>
              <option value="Jameel Noori Nastaleeq">Jameel Noori Nastaleeq</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-zinc-400 mb-1">Box Density</label>
            <select
              value={settings.box_density}
              onChange={(e) => onChange({ ...settings, box_density: e.target.value as DocumentarySettings['box_density'] })}
              className="w-full bg-zinc-950 border border-zinc-700 rounded-lg px-2 py-1 text-xs text-zinc-100"
            >
              <option value="low">Low (Names Only)</option>
              <option value="medium">Medium (Names + Roles + Years)</option>
              <option value="high">High (All Dates &amp; Places)</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-zinc-400 mb-1">Placement</label>
            <select
              value={settings.box_placement}
              onChange={(e) => onChange({ ...settings, box_placement: e.target.value as DocumentarySettings['box_placement'] })}
              className="w-full bg-zinc-950 border border-zinc-700 rounded-lg px-2 py-1 text-xs text-zinc-100"
            >
              <option value="lower_third">Lower Third (Safe Area)</option>
              <option value="beside_photo">Beside Framed Photo</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-4">
          <div className="flex-1 min-w-[180px]">
            <label className="block text-[11px] text-zinc-400 mb-1">
              Typing Speed: <span className="text-yellow-400 font-semibold">{settings.typing_speed} chars/sec</span>
            </label>
            <input
              type="range"
              min={15}
              max={50}
              step={1}
              value={settings.typing_speed}
              onChange={(e) => onChange({ ...settings, typing_speed: Number(e.target.value) })}
              className="w-full accent-yellow-400"
            />
          </div>

          <label className="flex items-center gap-1.5 text-xs text-zinc-300 cursor-pointer pt-3">
            <input
              type="checkbox"
              checked={settings.typing_sound}
              onChange={(e) => onChange({ ...settings, typing_sound: e.target.checked })}
              className="accent-yellow-400"
            />
            Soft Typewriter Sound
          </label>
        </div>
      </div>

      {/* Presets */}
      <div className="border-t border-zinc-800 pt-3 space-y-2">
        <div className="flex items-center gap-2">
          <Sparkles className="w-3.5 h-3.5 text-amber-400" />
          <span className="text-xs font-medium text-zinc-300">Style Presets</span>
        </div>
        <div className="flex gap-2">
          <input
            type="text"
            value={presetName}
            onChange={(e) => setPresetName(e.target.value)}
            placeholder="Preset name (e.g. Urdu History)"
            className="flex-1 bg-zinc-950 border border-zinc-700 rounded-lg px-2.5 py-1 text-xs text-zinc-100"
          />
          <button
            type="button"
            onClick={savePreset}
            className="px-3 py-1 bg-amber-500 hover:bg-amber-400 text-black font-medium rounded-lg text-xs flex items-center gap-1"
          >
            <Save className="w-3 h-3" /> Save
          </button>
        </div>
        {Object.keys(presets).length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {Object.entries(presets).map(([name, p]) => (
              <div key={name} className="flex items-center bg-zinc-800 rounded-md overflow-hidden text-xs">
                <button
                  type="button"
                  onClick={() => onChange(p)}
                  className="px-2 py-1 text-zinc-200 hover:bg-zinc-700"
                >
                  {name}
                </button>
                <button
                  type="button"
                  onClick={() => deletePreset(name)}
                  className="px-1.5 py-1 text-zinc-400 hover:text-red-400"
                  title="Delete preset"
                >
                  <Trash2 className="w-3 h-3" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
