import React, { useState } from 'react';
import { Download, CheckCircle, FileText, Film, Layers } from 'lucide-react';
import { api } from '../services/api';

interface ExportModalProps {
  isOpen: boolean;
  onClose: () => void;
  projectId: string;
  projectName: string;
}

export const ExportModal: React.FC<ExportModalProps> = ({
  isOpen,
  onClose,
  projectId,
  projectName,
}) => {
  const [aspectRatios, setAspectRatios] = useState<string[]>(['16:9']);
  const [resolution, setResolution] = useState('1080p');
  const [fps, setFps] = useState(30);
  const [includeSrt, setIncludeSrt] = useState(true);
  const [includeCredits, setIncludeCredits] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [exportDone, setExportDone] = useState(false);

  if (!isOpen) return null;

  const toggleRatio = (ratio: string) => {
    if (aspectRatios.includes(ratio)) {
      if (aspectRatios.length > 1) {
        setAspectRatios(aspectRatios.filter((r) => r !== ratio));
      }
    } else {
      setAspectRatios([...aspectRatios, ratio]);
    }
  };

  const [exportedVideos, setExportedVideos] = useState<any[]>([]);

  const handleExport = async () => {
    if (!projectId) return;
    setExporting(true);
    setExportDone(false);
    try {
      const res = await api.post(`/projects/${projectId}/export`, {
        project_id: projectId,
        aspect_ratios: aspectRatios,
        resolution,
        fps,
        quality: 'high',
        include_captions_srt: includeSrt,
        include_credits: includeCredits,
      });
      setExportedVideos(res.data.exports || []);
      setExportDone(true);
    } catch (e) {
      console.error(e);
      alert('Error triggering export queue');
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
      <div className="bg-studio-panel border border-studio-border rounded-xl w-full max-w-lg overflow-hidden shadow-2xl flex flex-col">
        {/* Header */}
        <div className="px-6 py-4 border-b border-studio-border flex justify-between items-center bg-studio-surface/50">
          <div className="flex items-center space-x-2">
            <Download className="w-5 h-5 text-indigo-400" />
            <h2 className="text-base font-bold text-white tracking-wide">Export Video & Media Assets</h2>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-white transition">✕</button>
        </div>

        {/* Export Form */}
        <div className="p-6 space-y-5">
          {/* Multi-ratio selection */}
          <div>
            <label className="block text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">
              Select Output Aspect Ratios (Multi-Export)
            </label>
            <div className="grid grid-cols-4 gap-2">
              {['16:9', '9:16', '1:1', '4:5'].map((r) => {
                const isSelected = aspectRatios.includes(r);
                return (
                  <button
                    key={r}
                    type="button"
                    onClick={() => toggleRatio(r)}
                    className={`py-2 px-3 rounded-lg border text-xs font-mono font-bold transition flex flex-col items-center justify-center ${
                      isSelected
                        ? 'bg-indigo-600/30 border-indigo-500 text-white'
                        : 'bg-studio-surface border-studio-border text-gray-400 hover:text-white'
                    }`}
                  >
                    <span>{r}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase tracking-wider mb-1">Resolution</label>
              <select
                value={resolution}
                onChange={(e) => setResolution(e.target.value)}
                className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
              >
                <option value="720p">720p HD</option>
                <option value="1080p">1080p Full HD (Recommended)</option>
                <option value="4k">4K Ultra HD</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-400 uppercase tracking-wider mb-1">Frame Rate</label>
              <select
                value={fps}
                onChange={(e) => setFps(parseInt(e.target.value))}
                className="w-full bg-studio-surface border border-studio-border rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
              >
                <option value={24}>24 fps (Cinematic)</option>
                <option value={30}>30 fps (Web Standard)</option>
                <option value={60}>60 fps (Smooth Motion)</option>
              </select>
            </div>
          </div>

          <div className="space-y-2 pt-2 border-t border-studio-border">
            <label className="flex items-center space-x-2 text-xs text-gray-300 cursor-pointer">
              <input
                type="checkbox"
                checked={includeSrt}
                onChange={(e) => setIncludeSrt(e.target.checked)}
                className="rounded text-indigo-600 focus:ring-0"
              />
              <span>Export Captions file (.srt)</span>
            </label>

            <label className="flex items-center space-x-2 text-xs text-gray-300 cursor-pointer">
              <input
                type="checkbox"
                checked={includeCredits}
                onChange={(e) => setIncludeCredits(e.target.checked)}
                className="rounded text-indigo-600 focus:ring-0"
              />
              <span>Generate Credits & Royalty-Free Attributions file (.txt)</span>
            </label>
          </div>

          {exportDone && (
            <div className="space-y-2">
              <div className="p-3 bg-emerald-950/30 border border-emerald-600/40 rounded-lg text-emerald-400 text-xs flex items-center space-x-2">
                <CheckCircle className="w-4 h-4 flex-shrink-0" />
                <span>Master video(s) rendered successfully!</span>
              </div>
              <div className="space-y-1.5">
                {exportedVideos.map((ev, i) => (
                  <a
                    key={i}
                    href={`http://127.0.0.1:8000${ev.video_url}`}
                    download
                    className="flex items-center justify-between p-2 bg-studio-surface border border-studio-border hover:border-indigo-500 rounded-lg text-xs text-white transition"
                  >
                    <span className="font-mono font-bold text-indigo-400">[{ev.aspect_ratio}] {ev.filename}</span>
                    <span className="text-[11px] bg-indigo-600 px-2 py-0.5 rounded">Download MP4</span>
                  </a>
                ))}
              </div>
            </div>
          )}

          <div className="flex justify-end space-x-3 pt-3 border-t border-studio-border">
            <button
              onClick={onClose}
              className="px-4 py-2 text-xs text-gray-400 hover:text-white transition"
            >
              Close
            </button>
            <button
              onClick={handleExport}
              disabled={exporting}
              className="px-5 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg text-xs font-bold transition flex items-center space-x-1.5 shadow-lg shadow-indigo-600/30"
            >
              <Download className="w-4 h-4" />
              <span>{exporting ? 'Rendering...' : 'Start Export Queue'}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
