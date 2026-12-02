import React, { useState, useEffect } from 'react';
import {
  Layers,
  Sparkles,
  Video,
  Image,
  Mic,
  Settings as SettingsIcon,
  Download,
  Plus,
  Play,
  Share2,
  FolderOpen,
  Film,
  Activity,
  SlidersHorizontal
} from 'lucide-react';
import { Project, Scene, StockItem } from './types';
import { api, WS_BASE } from './services/api';
import { NewProjectModal } from './components/NewProjectModal';
import { StockBrowser } from './components/StockBrowser';
import { AIStudio } from './components/AIStudio';
import { VoiceLibrary } from './components/VoiceLibrary';
import { SettingsView } from './components/SettingsView';
import { TimelineEditor } from './components/TimelineEditor';
import { PreviewPlayer } from './components/PreviewPlayer';
import { SceneCards } from './components/SceneCards';
import { ExportModal } from './components/ExportModal';

export const App: React.FC = () => {
  const [currentTab, setCurrentTab] = useState<'scenes' | 'stock' | 'ai' | 'voices' | 'settings'>('scenes');
  const [isNewProjectOpen, setIsNewProjectOpen] = useState(false);
  const [isExportOpen, setIsExportOpen] = useState(false);
  const [activeProject, setActiveProject] = useState<Project | null>(null);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(15.0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [previewVideoUrl, setPreviewVideoUrl] = useState<string | undefined>();
  const [jobProgress, setJobProgress] = useState<{ step: string; progress: number; message: string } | null>(null);

  // Initialize or fetch first project
  useEffect(() => {
    loadProjects();
  }, []);

  // Connect WebSocket when activeProject changes
  useEffect(() => {
    if (!activeProject?.id) return;
    const ws = new WebSocket(`${WS_BASE}/${activeProject.id}`);
    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        setJobProgress({
          step: data.step,
          progress: data.progress,
          message: data.message,
        });
        if (data.payload?.final_video_url) {
          const fname = data.payload.final_video_url.split('/').pop();
          setPreviewVideoUrl(`http://127.0.0.1:8000/api/video-stream/${fname}?t=${Date.now()}`);
        }
        if (data.payload?.scenes) {
          setActiveProject((prev) => prev ? { ...prev, scenes: data.payload.scenes } : prev);
        }
      } catch (err) {
        console.error('WS parse error', err);
      }
    };
    return () => ws.close();
  }, [activeProject?.id]);

  const loadProjects = async () => {
    try {
      const res = await api.get('/projects');
      if (res.data && res.data.length > 0) {
        const proj = res.data[0];
        setActiveProject(proj);
        const videoRatio = proj.aspect_ratio ? proj.aspect_ratio.replace(':', '_') : '16_9';
        setPreviewVideoUrl(`http://127.0.0.1:8000/api/video-stream/${proj.id}_${videoRatio}.mp4?t=${Date.now()}`);
      } else {
        // Create an initial sample project
        const sample = await api.post('/projects', {
          name: 'The Dawn of AI Cinema',
          script:
            'Artificial intelligence is completely redefining the frontier of human creativity. ' +
            'From intelligent algorithms to majestic digital art, possibilities are endless. ' +
            'Creators now harness machine learning to craft breathtaking cinematic realities. ' +
            'The horizon of modern cinema has transformed forever. ' +
            'Step boldly into the new dawn of autonomous production.',
          aspect_ratio: '16:9',
          media_type: 'mixed',
          working_mode: 'auto',
          voice: 'en-US-ChristopherNeural',
          caption_style: 'tiktok_highlight',
          music: 'lofi_ambient',
          color_grade: 'cinematic',
        });
        const created = await api.get(`/projects/${sample.data.id}`);
        setActiveProject(created.data);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const handleStartAutoEdit = async () => {
    if (!activeProject) return;
    try {
      setJobProgress({ step: 'init', progress: 5.0, message: 'Initiating AutoCut Studio Pipeline...' });
      await api.post(`/projects/${activeProject.id}/generate-auto`);
    } catch (e) {
      console.error(e);
      alert('Error initiating auto editing.');
    }
  };

  const handleUpdateSceneText = async (idx: number, newText: string) => {
    if (!activeProject) return;
    const newScenes = [...activeProject.scenes];
    newScenes[idx].text = newText;
    setActiveProject({ ...activeProject, scenes: newScenes });
    try {
      await api.put(`/projects/${activeProject.id}`, { scenes: newScenes });
      const res = await api.post(`/projects/${activeProject.id}/scenes/${idx}/regenerate-audio`);
      if (res.data.scenes) {
        setActiveProject((prev) => prev ? { ...prev, scenes: res.data.scenes } : prev);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const [regeneratingIdx, setRegeneratingIdx] = useState<number | null>(null);

  const handleAutoFillScene = async (idx: number) => {
    if (!activeProject) return;
    try {
      setRegeneratingIdx(idx);
      if (idx === -1) {
        const res = await api.post(`/projects/${activeProject.id}/analyze`);
        if (res.data.scenes) {
          setActiveProject((prev) => prev ? { ...prev, scenes: res.data.scenes } : prev);
        }
      } else {
        const res = await api.post(`/projects/${activeProject.id}/scenes/${idx}/auto-fill`);
        if (res.data.scenes) {
          setActiveProject((prev) => prev ? { ...prev, scenes: [...res.data.scenes] } : prev);
        }
        // Force refresh preview video player immediately so the user sees the newly swapped clip!
        const videoRatio = activeProject.aspect_ratio ? activeProject.aspect_ratio.replace(':', '_') : '16_9';
        setPreviewVideoUrl(`http://127.0.0.1:8000/api/video-stream/${activeProject.id}_${videoRatio}.mp4?t=${Date.now()}`);
      }
    } catch (e) {
      console.error(e);
      alert('Failed to regenerate scene. Please try again.');
    } finally {
      setRegeneratingIdx(null);
    }
  };

  const [selectedSceneIdx, setSelectedSceneIdx] = useState<number>(0);

  const handleUpdateSceneMediaUrl = async (idx: number, mediaUrl: string) => {
    if (!activeProject) return;
    const newScenes = [...activeProject.scenes];
    const isYouTube = mediaUrl.includes('youtube.com') || mediaUrl.includes('youtu.be');
    newScenes[idx].media_url = mediaUrl;
    newScenes[idx].source = isYouTube ? 'youtube' : 'custom';
    newScenes[idx].attribution = isYouTube ? 'YouTube Clip' : 'Custom Media';
    setActiveProject({ ...activeProject, scenes: newScenes });
    try {
      await api.put(`/projects/${activeProject.id}`, { scenes: newScenes });
    } catch (e) {
      console.error(e);
    }
  };

  const handleStockClipSelect = async (item: StockItem) => {
    if (!activeProject || !activeProject.scenes.length) return;
    const targetIdx = selectedSceneIdx < activeProject.scenes.length ? selectedSceneIdx : 0;
    const newScenes = [...activeProject.scenes];
    newScenes[targetIdx].media_url = item.download_url;
    newScenes[targetIdx].thumbnail = item.thumbnail;
    newScenes[targetIdx].source = item.source;
    newScenes[targetIdx].attribution = item.attribution;
    setActiveProject({ ...activeProject, scenes: newScenes });
    await api.put(`/projects/${activeProject.id}`, { scenes: newScenes });
  };

  return (
    <div className="flex flex-col h-screen w-screen bg-studio-bg text-white overflow-hidden select-none font-sans">
      {/* Top Studio Bar */}
      <header className="h-12 bg-studio-panel border-b border-studio-border px-4 flex justify-between items-center z-20">
        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-2">
            <div className="w-7 h-7 rounded-lg bg-gradient-to-tr from-indigo-600 to-purple-500 flex items-center justify-center font-black text-sm shadow-md shadow-indigo-600/30">
              AC
            </div>
            <span className="font-extrabold text-sm tracking-wide bg-gradient-to-r from-white to-gray-400 bg-clip-text text-transparent">
              AutoCut Studio
            </span>
          </div>

          <div className="h-4 w-px bg-studio-border" />

          {/* Project Title & Mode Indicator */}
          <div className="flex items-center space-x-2 text-xs">
            <span className="font-semibold text-gray-200">{activeProject?.name || 'Untitled'}</span>
            <span className="px-2 py-0.5 rounded bg-indigo-600/20 text-indigo-400 font-mono text-[10px] uppercase border border-indigo-500/30">
              {activeProject?.working_mode || 'auto'} mode
            </span>
            <span className="px-2 py-0.5 rounded bg-studio-surface text-gray-400 font-mono text-[10px] uppercase border border-studio-border">
              {activeProject?.aspect_ratio || '16:9'}
            </span>
          </div>
        </div>

        {/* Global Action Center */}
        <div className="flex items-center space-x-2">
          {jobProgress && (
            <div className="flex items-center space-x-2 bg-indigo-950/40 border border-indigo-500/30 px-3 py-1 rounded-full text-xs">
              <Activity className="w-3.5 h-3.5 text-indigo-400 animate-spin" />
              <span className="text-indigo-300 font-medium">{jobProgress.message}</span>
              <span className="font-mono text-indigo-400 font-bold">{Math.round(jobProgress.progress)}%</span>
            </div>
          )}

          <button
            onClick={handleStartAutoEdit}
            className="flex items-center space-x-1.5 px-3 py-1.5 bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white rounded-lg text-xs font-bold transition shadow-lg shadow-indigo-600/30"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>Generate Video</span>
          </button>

          <button
            onClick={() => setIsNewProjectOpen(true)}
            className="flex items-center space-x-1 px-3 py-1.5 bg-studio-surface hover:bg-studio-card text-gray-300 hover:text-white rounded-lg text-xs font-medium border border-studio-border transition"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>New Project</span>
          </button>

          <button
            onClick={() => setIsExportOpen(true)}
            className="flex items-center space-x-1 px-3 py-1.5 bg-studio-surface hover:bg-studio-card text-gray-300 hover:text-white rounded-lg text-xs font-medium border border-studio-border transition"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Export Master</span>
          </button>
        </div>
      </header>

      {/* Main Workspace Body */}
      <div className="flex-1 flex overflow-hidden">
        {/* Leftmost Navigation Strip */}
        <aside className="w-14 bg-studio-panel border-r border-studio-border flex flex-col items-center py-3 space-y-4 z-10">
          <button
            onClick={() => setCurrentTab('scenes')}
            className={`p-2.5 rounded-xl transition flex flex-col items-center space-y-1 ${
              currentTab === 'scenes' ? 'bg-indigo-600 text-white' : 'text-gray-400 hover:text-white hover:bg-studio-surface'
            }`}
            title="Script & Scenes"
          >
            <Layers className="w-5 h-5" />
            <span className="text-[9px] font-bold">Scenes</span>
          </button>

          <button
            onClick={() => setCurrentTab('stock')}
            className={`p-2.5 rounded-xl transition flex flex-col items-center space-y-1 ${
              currentTab === 'stock' ? 'bg-indigo-600 text-white' : 'text-gray-400 hover:text-white hover:bg-studio-surface'
            }`}
            title="Stock Media Browser"
          >
            <Film className="w-5 h-5" />
            <span className="text-[9px] font-bold">Stock</span>
          </button>

          <button
            onClick={() => setCurrentTab('ai')}
            className={`p-2.5 rounded-xl transition flex flex-col items-center space-y-1 ${
              currentTab === 'ai' ? 'bg-indigo-600 text-white' : 'text-gray-400 hover:text-white hover:bg-studio-surface'
            }`}
            title="AI Studio"
          >
            <Sparkles className="w-5 h-5" />
            <span className="text-[9px] font-bold">AI Studio</span>
          </button>

          <button
            onClick={() => setCurrentTab('voices')}
            className={`p-2.5 rounded-xl transition flex flex-col items-center space-y-1 ${
              currentTab === 'voices' ? 'bg-indigo-600 text-white' : 'text-gray-400 hover:text-white hover:bg-studio-surface'
            }`}
            title="Voiceover TTS"
          >
            <Mic className="w-5 h-5" />
            <span className="text-[9px] font-bold">Voices</span>
          </button>

          <div className="flex-1" />

          <button
            onClick={() => setCurrentTab('settings')}
            className={`p-2.5 rounded-xl transition flex flex-col items-center space-y-1 ${
              currentTab === 'settings' ? 'bg-indigo-600 text-white' : 'text-gray-400 hover:text-white hover:bg-studio-surface'
            }`}
            title="Settings"
          >
            <SettingsIcon className="w-5 h-5" />
            <span className="text-[9px] font-bold">Settings</span>
          </button>
        </aside>

        {/* Tab Drawer Panel */}
        {currentTab !== 'settings' && (
          <div className="w-96 h-full flex flex-col bg-studio-panel">
            {currentTab === 'scenes' && (
              <SceneCards
                scenes={activeProject?.scenes || []}
                onUpdateSceneText={handleUpdateSceneText}
                onAutoFillScene={handleAutoFillScene}
                onUpdateSceneMediaUrl={handleUpdateSceneMediaUrl}
                regeneratingIndex={regeneratingIdx}
              />
            )}
            {currentTab === 'stock' && (
              <StockBrowser onSelectMedia={handleStockClipSelect} />
            )}
            {currentTab === 'ai' && (
              <AIStudio onAddToTimeline={(m) => {
                if (!activeProject || !activeProject.scenes.length) return;
                const newScenes = [...activeProject.scenes];
                newScenes[0].media_url = m.url;
                newScenes[0].source = 'ai';
                newScenes[0].media_type = m.media_type;
                setActiveProject({ ...activeProject, scenes: newScenes });
              }} />
            )}
            {currentTab === 'voices' && (
              <VoiceLibrary
                currentVoice={activeProject?.voice || 'en-US-ChristopherNeural'}
                onSelectVoice={async (v) => {
                  if (!activeProject) return;
                  setActiveProject((prev) => prev ? { ...prev, voice: v } : prev);
                  try {
                    await api.put(`/projects/${activeProject.id}`, { voice: v });
                  } catch (err) {
                    console.error('Failed to save selected voice:', err);
                  }
                }}
              />
            )}
          </div>
        )}

        {/* Center / Main Content Area */}
        {currentTab === 'settings' ? (
          <SettingsView />
        ) : (
          <div className="flex-1 flex flex-col overflow-hidden">
            {/* Center Player */}
            <PreviewPlayer
              videoUrl={previewVideoUrl}
              aspectRatio={activeProject?.aspect_ratio || '16:9'}
              isPlaying={isPlaying}
              onTogglePlay={() => setIsPlaying((p) => !p)}
              currentTime={currentTime}
              onTimeUpdate={(t) => setCurrentTime(t)}
              onDurationChange={(d) => {
                if (d && !isNaN(d)) setDuration(d);
              }}
            />

            {/* Bottom Timeline */}
            <TimelineEditor
              scenes={activeProject?.scenes || []}
              clips={activeProject?.timeline || []}
              currentTime={currentTime}
              duration={duration}
              onSeek={(t) => setCurrentTime(t)}
              onSplitClip={() => {}}
              onDeleteClip={() => {}}
            />
          </div>
        )}
      </div>

      {/* Modals */}
      <NewProjectModal
        isOpen={isNewProjectOpen}
        onClose={() => setIsNewProjectOpen(false)}
        onProjectCreated={(p) => setActiveProject(p)}
      />

      <ExportModal
        isOpen={isExportOpen}
        onClose={() => setIsExportOpen(false)}
        projectId={activeProject?.id || ''}
        projectName={activeProject?.name || ''}
      />
    </div>
  );
};
export default App;
