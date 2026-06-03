import React, { ChangeEvent, useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { Download, FileVideo, FolderInput, Play, RefreshCw, RotateCcw, UploadCloud } from "lucide-react";
import "./styles.css";

const API_BASE = "";

type ApiResponse<T> = {
  code: number;
  msg: string;
  data: T;
};

type TaskInfo = {
  taskId: string;
  filename: string;
  videoName?: string;
  status: string;
  progress: number;
  duration?: number | null;
  width?: number | null;
  height?: number | null;
  fps?: number | null;
  codec?: string | null;
  resultUrl: string | null;
  errorMsg: string | null;
  errorMessage?: string | null;
};

type Segment = {
  id: number;
  segmentIndex?: number | null;
  startTime: number;
  endTime: number;
  eventTime: number;
  eventType: string | null;
  score: number | null;
  confidence?: number | null;
  reason: string | null;
  asrText: string | null;
  subtitleText?: string | null;
  narrationText: string | null;
};

const statusLabel: Record<string, string> = {
  UPLOADED: "已上传",
  PENDING: "待处理",
  PROCESSING: "处理中",
  EXTRACTING_AUDIO: "提取音频",
  TRANSCRIBING: "语音识别",
  DETECTING: "识别片段",
  ANALYZING: "分析片段",
  CLIPPING: "裁剪视频",
  COMMENTARY: "生成解说",
  GENERATING_SCRIPT: "生成解说",
  TTS: "生成配音",
  GENERATING_VOICE: "生成配音",
  COMPOSING: "合成视频",
  SUCCESS: "处理成功",
  FAILED: "处理失败"
};

function App() {
  const [file, setFile] = useState<File | null>(null);
  const [localPath, setLocalPath] = useState("");
  const [task, setTask] = useState<TaskInfo | null>(null);
  const [segments, setSegments] = useState<Segment[]>([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const inputRef = useRef<HTMLInputElement | null>(null);

  const isActive = task && !["SUCCESS", "FAILED", "PENDING", "UPLOADED"].includes(task.status);

  useEffect(() => {
    if (!task?.taskId || !isActive) return;
    const timer = window.setInterval(() => {
      refreshTask(task.taskId);
    }, 2500);
    return () => window.clearInterval(timer);
  }, [task?.taskId, isActive]);

  useEffect(() => {
    if (task?.status === "SUCCESS") {
      loadSegments(task.taskId);
    }
  }, [task?.status, task?.taskId]);

  const progressText = useMemo(() => {
    if (!task) return "等待上传";
    return `${statusLabel[task.status] ?? task.status} · ${task.progress}%`;
  }, [task]);

  function onFileChange(event: ChangeEvent<HTMLInputElement>) {
    const selected = event.target.files?.[0] ?? null;
    setFile(selected);
    setMessage("");
  }

  async function upload() {
    if (!file) return;
    setBusy(true);
    setMessage("正在上传视频...");
    try {
      const formData = new FormData();
      formData.append("file", file);
      const response = await fetch(`${API_BASE}/api/videos/upload`, {
        method: "POST",
        body: formData
      });
      const payload: ApiResponse<{ taskId: string; videoName?: string; status: string }> = await response.json();
      if (!response.ok) throw new Error((payload as any).detail ?? payload.msg ?? "上传失败");
      setTask({
        taskId: payload.data.taskId,
        filename: payload.data.videoName ?? file.name,
        videoName: payload.data.videoName ?? file.name,
        status: payload.data.status,
        progress: 0,
        resultUrl: null,
        errorMsg: null
      });
      setSegments([]);
      setMessage("上传完成，可以启动处理任务。");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "上传失败");
    } finally {
      setBusy(false);
    }
  }

  async function createFromPath() {
    const videoPath = localPath.trim();
    if (!videoPath) return;
    setBusy(true);
    setMessage("正在创建本地视频任务...");
    try {
      const response = await fetch(`${API_BASE}/api/videos/from-path`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ videoPath })
      });
      const payload: ApiResponse<{ taskId: string; videoName?: string; status: string }> = await response.json();
      if (!response.ok) throw new Error((payload as any).detail ?? payload.msg ?? "创建任务失败");
      setTask({
        taskId: payload.data.taskId,
        filename: payload.data.videoName ?? videoPath,
        videoName: payload.data.videoName ?? videoPath,
        status: payload.data.status,
        progress: 0,
        resultUrl: null,
        errorMsg: null
      });
      setSegments([]);
      setMessage("本地视频任务已创建，可以启动处理。");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "创建任务失败");
    } finally {
      setBusy(false);
    }
  }

  async function startTask() {
    if (!task) return;
    setBusy(true);
    setMessage("任务已提交，正在等待后端处理。");
    try {
      const response = await fetch(`${API_BASE}/api/videos/${task.taskId}/process`, { method: "POST" });
      const payload: ApiResponse<{ taskId: string; status: string }> = await response.json();
      if (!response.ok) throw new Error((payload as any).detail ?? payload.msg ?? "启动失败");
      setTask((prev) => (prev ? { ...prev, status: payload.data.status, progress: Math.max(prev.progress, 1) } : prev));
      await refreshTask(task.taskId);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "启动失败");
    } finally {
      setBusy(false);
    }
  }

  async function retryTask() {
    if (!task) return;
    setBusy(true);
    setMessage("正在重新提交失败任务。");
    try {
      const response = await fetch(`${API_BASE}/api/videos/${task.taskId}/retry`, { method: "POST" });
      const payload: ApiResponse<{ taskId: string; status: string }> = await response.json();
      if (!response.ok) throw new Error((payload as any).detail ?? payload.msg ?? "重试失败");
      setTask((prev) => (prev ? { ...prev, status: payload.data.status, progress: 1, errorMsg: null } : prev));
      await refreshTask(task.taskId);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "重试失败");
    } finally {
      setBusy(false);
    }
  }

  async function refreshTask(taskId = task?.taskId) {
    if (!taskId) return;
    const response = await fetch(`${API_BASE}/api/videos/${taskId}`);
    const payload: ApiResponse<TaskInfo> = await response.json();
    if (response.ok) {
      setTask(payload.data);
      if (payload.data.status === "FAILED") setMessage(payload.data.errorMsg ?? payload.data.errorMessage ?? "任务失败");
    }
  }

  async function loadSegments(taskId = task?.taskId) {
    if (!taskId) return;
    const response = await fetch(`${API_BASE}/api/videos/${taskId}/segments`);
    const payload: ApiResponse<Segment[]> = await response.json();
    if (response.ok) setSegments(payload.data);
  }

  return (
    <main className="app-shell">
      <section className="workspace">
        <header className="topbar">
          <div>
            <h1>足球精彩进球集锦自动剪辑</h1>
            <p>上传比赛视频，后端自动完成音频分析、片段裁剪、解说配音、字幕和 MP4 合成。</p>
          </div>
          <button className="icon-button" onClick={() => task && refreshTask()} title="刷新任务" disabled={!task}>
            <RefreshCw size={18} />
          </button>
        </header>

        <div className="layout">
          <section className="panel upload-panel">
            <div className="dropzone" onClick={() => inputRef.current?.click()}>
              <input ref={inputRef} type="file" accept=".mp4,.mov,.mkv,.webm,video/*" onChange={onFileChange} />
              <UploadCloud size={34} />
              <strong>{file ? file.name : "选择足球赛事视频"}</strong>
              <span>支持 mp4、mov、mkv、webm</span>
            </div>
            <div className="actions">
              <button className="primary" onClick={upload} disabled={!file || busy}>
                <FileVideo size={17} />
                上传
              </button>
              <button onClick={startTask} disabled={!task || busy || task.status === "SUCCESS"}>
                <Play size={17} />
                启动处理
              </button>
              <button onClick={retryTask} disabled={!task || busy || task.status !== "FAILED"}>
                <RotateCcw size={17} />
                重试
              </button>
            </div>
            <div className="local-path">
              <input
                value={localPath}
                onChange={(event) => setLocalPath(event.target.value)}
                placeholder="D:\\Projects\\own\\video\\downloads\\match.mp4"
              />
              <button onClick={createFromPath} disabled={!localPath.trim() || busy}>
                <FolderInput size={17} />
                使用本地路径
              </button>
            </div>
            {message && <p className="message">{message}</p>}
          </section>

          <section className="panel status-panel">
            <div className="status-head">
              <span>任务状态</span>
              <strong>{progressText}</strong>
            </div>
            <div className="progress-track">
              <div className="progress-fill" style={{ width: `${task?.progress ?? 0}%` }} />
            </div>
            <dl>
              <div>
                <dt>任务编号</dt>
                <dd>{task?.taskId ?? "-"}</dd>
              </div>
              <div>
                <dt>文件名</dt>
                <dd>{task?.videoName ?? task?.filename ?? "-"}</dd>
              </div>
              <div>
                <dt>视频信息</dt>
                <dd>{formatVideoInfo(task)}</dd>
              </div>
              <div>
                <dt>失败原因</dt>
                <dd>{task?.errorMsg ?? "-"}</dd>
              </div>
            </dl>
            <a
              className={`download ${task?.resultUrl ? "" : "disabled"}`}
              href={task?.resultUrl ? `${API_BASE}${task.resultUrl}` : undefined}
            >
              <Download size={17} />
              下载最终视频
            </a>
          </section>
        </div>

        <section className="segments">
          <div className="section-title">
            <h2>精彩片段</h2>
            <span>{segments.length} 个候选片段</span>
          </div>
          <div className="segment-list">
            {segments.length === 0 ? (
              <div className="empty">任务成功后会显示片段时间、评分、识别原因和生成的解说文案。</div>
            ) : (
              segments.map((segment) => <SegmentRow key={segment.id} segment={segment} />)
            )}
          </div>
        </section>
      </section>
    </main>
  );
}

function SegmentRow({ segment }: { segment: Segment }) {
  return (
    <article className="segment-row">
      <div className="segment-meta">
        <strong>{formatTime(segment.startTime)} - {formatTime(segment.endTime)}</strong>
        <span>
          #{segment.segmentIndex ?? segment.id} · {segment.eventType ?? "unknown"} · 置信度{" "}
          {(segment.confidence ?? segment.score)?.toFixed(2) ?? "-"}
        </span>
        <span>事件 {formatTime(segment.eventTime)} · 评分 {segment.score?.toFixed(2) ?? "-"}</span>
      </div>
      <div>
        <p>{segment.reason ?? "暂无识别原因"}</p>
        {segment.subtitleText && <small className="subtitle-text">{segment.subtitleText}</small>}
        <small>{segment.narrationText ?? "暂无解说文案"}</small>
      </div>
    </article>
  );
}

function formatVideoInfo(task: TaskInfo | null) {
  if (!task?.duration) return "-";
  const size = task.width && task.height ? `${task.width}x${task.height}` : "未知分辨率";
  const fps = task.fps ? `${task.fps.toFixed(2)} fps` : "未知帧率";
  const codec = task.codec ?? "未知编码";
  return `${formatTime(task.duration)} · ${size} · ${fps} · ${codec}`;
}

function formatTime(value: number) {
  const minutes = Math.floor(value / 60);
  const seconds = Math.floor(value % 60);
  return `${minutes}:${seconds.toString().padStart(2, "0")}`;
}

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
