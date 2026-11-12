<template>
  <AdminLayout active="content" title="短剧管理">
    <view class="title">
      <view
        ><h1>短剧管理</h1>
        <p>管理短剧上架状态，操作会同步到用户端</p></view
      >
      <view v-if="can('admin.content.write')" class="title-actions"
        ><button class="primary" @click="openAdd">＋ 新增短剧</button
        ><button @click="batch(true)">批量上架</button
        ><button class="danger" @click="batch(false)">批量下架</button></view
      >
    </view>
    <view class="panel">
      <view class="filters"
        ><view class="search"
          >⌕<input v-model="keyword" placeholder="搜索短剧名称" /></view
        ><text
          v-for="x in statusFilters"
          :key="x.value"
          :class="{ active: status === x.value }"
          @click="status = x.value"
          >{{ x.label }} ({{
            x.value === "all"
              ? dramas.length
              : x.value === "online"
                ? online
                : offline
          }})</text
        ><text
          v-for="x in categories"
          :key="x"
          :class="{ active: category === x }"
          @click="category = x"
          >{{ x }}</text
        ></view
      >
      <view class="table-head"
        ><text class="wide">短剧信息</text><text>分类</text><text>集数</text
        ><text>上传进度</text><text>收益</text><text>状态</text
        ><text>操作</text></view
      >
      <view v-for="d in filtered" :key="d.id" class="row"
        ><view class="drama wide"
          ><image :src="d.cover" mode="aspectFill" /><view
            ><b>{{ d.title }}</b
            ><small>ID: {{ d.id }} · {{ d.views }}播放</small></view
          ></view
        ><text>{{ d.category }}</text
        ><text
          >{{
            d.sourceEpisodeCount || d.episodeCount || d.episodes.length
          }}集<small
            v-if="
              d.playableEpisodeCount !== undefined &&
              d.playableEpisodeCount !==
                (d.sourceEpisodeCount || d.episodeCount)
            "
            class="episode-note"
            >{{ d.playableEpisodeCount }}集可播</small
          ></text
        ><view class="row-progress"
          ><view
            ><i
              :style="{
                width: `${d.uploadProgress ?? (d.uploadStatus === 'ready' || !d.uploadStatus ? 100 : 0)}%`,
              }"
            ></i></view
          ><small
            v-if="
              d.uploadStatus === 'updating' ||
              d.uploadStatus === 'paused' ||
              d.uploadStatus === 'failed'
            "
            >第{{ d.uploadCurrent || 1 }}集 /
            {{ d.sourceEpisodeCount || d.episodeCount || d.episodes.length }}集
            · {{ d.uploadProgress || 0 }}%</small
          ><small v-else>{{ d.uploadProgress ?? 100 }}%</small></view
        ><text class="earning">¥{{ d.baseEarning.toFixed(1) }} 元</text
        ><text
          ><i :class="statusClass(d)">{{ statusText(d) }}</i></text
        ><view class="actions"
          ><template v-if="d.uploadStatus === 'updating'"
            ><button @click="pauseUpload(d.id)">暂停</button
            ><button class="cancel" @click="cancelUpload(d.id)">取消上传</button
            ><button v-if="can('admin.content.delete')" class="delete" @click="removeDrama(d)">
              删除
            </button></template
          ><template
            v-else-if="
              d.uploadStatus === 'paused' || d.uploadStatus === 'failed'
            "
            ><button class="resume" @click="startUpload(d.id)">继续上传</button
            ><button class="cancel" @click="cancelUpload(d.id)">取消上传</button
            ><button v-if="can('admin.content.delete')" class="delete" @click="removeDrama(d)">
              删除
            </button></template
          ><template v-else
            ><button
              v-if="
                d.uploadStatus !== 'cancelled' && d.uploadStatus !== 'failed'
              "
              :class="{ down: d.isPublished }"
              @click="toggle(d)"
            >
              {{ d.isPublished ? "下架" : "上架" }}</button
            ><button v-if="can('admin.content.delete')" class="delete" @click="removeDrama(d)">
              删除
            </button></template
          ></view
        ></view
      >
      <view v-if="!filtered.length" class="empty">没有符合条件的短剧</view>
    </view>
    <view v-if="adding" class="mask" @click.self="adding = false">
      <view class="dialog">
        <view class="dialog-head"
          ><h2>新增短剧</h2>
          <text @click="adding = false">×</text></view
        >
        <view class="form">
          <label
            >剧名<input v-model="form.title" placeholder="请输入短剧名称"
          /></label>
          <label
            >分类<select v-model="form.category" class="category-select">
              <option v-for="item in categoryOptions" :key="item" :value="item">
                {{ item }}
              </option>
            </select></label
          >
          <view class="form-row"
            ><label
              >集数<input v-model="form.episodeCount" type="number" /></label
            ><label
              >基础收益<input v-model="form.baseEarning" type="digit" /></label
          ></view>
          <label
            >封面图片<view class="upload-line"
              ><button type="button" @click="pickCover">
                {{ uploading.cover ? "上传中…" : "选择图片" }}</button
              ><text>{{ form.coverName || "未选择文件" }}</text
              ><image
                v-if="coverPreview"
                class="cover-thumb"
                :src="coverPreview"
                mode="aspectFill"
                @dblclick.stop="openPreview"
                @click.stop="openPreview" /></view
          ></label>
          <label
            >剧集视频<view class="upload-line"
              ><button type="button" @click="pickVideo">
                {{
                  uploading.video ? "上传中…" : "选择视频文件/整部文件夹"
                }}</button
              ><text>{{ form.videoName || "未选择文件" }}</text></view
            ><view
              v-if="uploading.video || uploadProgress > 0"
              class="upload-progress"
              ><i :style="{ width: uploadProgress + '%' }"></i
              ><span>{{ uploadProgress }}%</span></view
            ><text v-if="uploadProgress > 0" class="progress-text"
              >已识别 {{ form.episodeCount }} 集，上传进度
              {{ uploadProgress }}%</text
            ></label
          >
          <label class="check"
            ><checkbox
              :checked="form.isVipOnly"
              @click="form.isVipOnly = !form.isVipOnly"
              color="#d9a832"
            />
            VIP 专属内容</label
          >
        </view>
        <view class="dialog-actions"
          ><button @click="adding = false">取消</button
          ><button class="primary" @click="saveAndQueue">
            保存并后台上传
          </button></view
        >
      </view>
    </view>
    <view
      v-if="previewVisible"
      class="preview-mask"
      @click="previewVisible = false"
      ><image
        class="preview-image"
        :src="coverPreview"
        mode="aspectFit"
        @click.stop="previewVisible = false"
      /><text class="preview-close">×</text></view
    >
  </AdminLayout>
</template>
<script setup lang="ts">
import { can } from "../../utils/access";
import { computed, ref, watch } from "vue";
import { onShow } from "@dcloudio/uni-app";
import AdminLayout from "../../components/AdminLayout.vue";
import { useDramaStore, type Drama } from "../../stores/drama";
type UploadTask = {
  id: string;
  dramaId: string;
  title: string;
  category: string;
  baseEarning: number;
  isVipOnly: boolean;
  cover: string;
  progress: number;
  status:
    | "queued"
    | "uploading"
    | "paused"
    | "cancelled"
    | "completed"
    | "failed";
  episodeCount: number;
  current: number;
  episodes: any[];
  videos: File[];
  images: File[];
  nextIndex: number;
  sent: number;
  coverUploaded: boolean;
  skipped?: number[];
  xhr?: XMLHttpRequest;
  error?: string;
};
const UPLOAD_DB = "shortmax-upload-queue-v1";
type SavedUploadTask = Omit<UploadTask, "xhr">;
function openUploadDb() {
  return new Promise<IDBDatabase | null>((resolve) => {
    if (typeof indexedDB === "undefined") {
      resolve(null);
      return;
    }
    const request = indexedDB.open(UPLOAD_DB, 1);
    request.onupgradeneeded = () =>
      request.result.createObjectStore("tasks", { keyPath: "dramaId" });
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => resolve(null);
  });
}
async function saveUploadTask(task: UploadTask) {
  const db = await openUploadDb();
  if (!db) return;
  await new Promise<void>((resolve) => {
    const tx = db.transaction("tasks", "readwrite");
    tx.objectStore("tasks").put({ ...task, xhr: undefined } as SavedUploadTask);
    tx.oncomplete = () => resolve();
    tx.onerror = () => resolve();
  });
}
async function removeSavedUploadTask(dramaId: string) {
  const db = await openUploadDb();
  if (!db) return;
  await new Promise<void>((resolve) => {
    const tx = db.transaction("tasks", "readwrite");
    tx.objectStore("tasks").delete(dramaId);
    tx.oncomplete = () => resolve();
    tx.onerror = () => resolve();
  });
}
async function loadSavedUploadTasks() {
  const db = await openUploadDb();
  if (!db) return [] as SavedUploadTask[];
  return await new Promise<SavedUploadTask[]>((resolve) => {
    const tx = db.transaction("tasks", "readonly");
    const request = tx.objectStore("tasks").getAll();
    request.onsuccess = () =>
      resolve((request.result || []) as SavedUploadTask[]);
    request.onerror = () => resolve([]);
  });
}
const store = useDramaStore();
const coverPreview = ref("");
const previewVisible = ref(false);
const pendingSeries = ref<{ videos: File[]; images: File[] } | null>(null);
const uploadQueue = ref<UploadTask[]>([]);
const resumeExistingId = ref<string | null>(null);
let restoringQueue = false;
async function restoreUploadQueue() {
  if (restoringQueue) return;
  restoringQueue = true;
  const resumeTasks: UploadTask[] = [];
  try {
    const saved = await loadSavedUploadTasks();
    for (const item of saved) {
      if (
        item.status === "completed" ||
        item.status === "cancelled" ||
        findTask(item.dramaId)
      )
        continue;
      const interrupted =
        item.status === "uploading" ||
        item.status === "queued" ||
        item.status === "failed";
      const restored = {
        ...item,
        status: interrupted ? "queued" : "paused",
        xhr: undefined,
      } as UploadTask;
      uploadQueue.value.push(restored);
      if (interrupted) resumeTasks.push(restored);
    }
  } finally {
    restoringQueue = false;
  }
  for (const task of resumeTasks) {
    void processSeriesUpload(task);
  }
}
async function syncAndRestore() {
  await restoreUploadQueue();
  await store.syncServerState();
}
onShow(() => void syncAndRestore());
void restoreUploadQueue();
function openPreview() {
  if (coverPreview.value) previewVisible.value = true;
}
function openNativePicker(kind: "cover" | "video") {
  if (typeof document === "undefined") return;
  const input = document.createElement("input");
  input.type = "file";
  input.accept = kind === "cover" ? "image/*" : "video/*,.zip,.rar,.7z";
  if (kind === "video") {
    input.multiple = true;
    input.setAttribute("webkitdirectory", "");
    input.setAttribute("directory", "");
  }
  input.onchange = (event) =>
    kind === "video" ? prepareVideoPick(event) : handlePick(kind, event);
  input.click();
}
function pickCover() {
  openNativePicker("cover");
}
function pickVideo() {
  openNativePicker("video");
}
function prepareVideoPick(event: Event) {
  const input = event.target as HTMLInputElement;
  const files = Array.from(input.files || []);
  const videos = files
    .filter(
      (f) =>
        f.type.startsWith("video/") ||
        /\.(mp4|m4v|mov|webm|mkv|avi)$/i.test(f.name),
    )
    .sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
  if (!videos.length) {
    uni.showToast({ title: "请选择视频文件或整部文件夹", icon: "none" });
    return;
  }
  const images = files.filter(
    (f) =>
      f.type.startsWith("image/") || /\.(jpg|jpeg|png|webp)$/i.test(f.name),
  );
  if (resumeExistingId.value) {
    const drama = dramas.find((item) => item.id === resumeExistingId.value);
    const task = findTask(resumeExistingId.value);
    if (drama && !task) {
      const queued = createUploadTask(drama.id, videos, images, drama);
      uploadQueue.value.push(queued);
      resumeExistingId.value = null;
      void saveUploadTask(queued);
      store.updateUploadState(
        drama.id,
        {
          uploadStatus: "paused",
          episodeCount: videos.length,
          uploadCurrent: queued.current,
          uploadProgress: queued.progress,
          isPublished: true,
        },
        true,
      );
      void processSeriesUpload(queued);
      uni.showToast({ title: "已关联，之后可直接继续上传", icon: "success" });
      return;
    }
    resumeExistingId.value = null;
  }
  if (!form.value.title.trim()) {
    const raw = (videos[0] as any).webkitRelativePath || videos[0].name;
    form.value.title =
      raw
        .split("/")
        .slice(-2, -1)[0]
        .replace(/[_-]?第?\d+集?.*$/, "") ||
      raw
        .split("/")
        .pop()
        ?.replace(/\.[^.]+$/, "") ||
      "";
  }
  form.value.videoName =
    videos.length === 1 ? videos[0].name : `已选择 ${videos.length} 集`;
  form.value.episodeCount = videos.length;
  pendingSeries.value = { videos, images };
  uploadProgress.value = 0;
  uni.showToast({ title: "已识别视频，点击保存后开始后台上传", icon: "none" });
}
function uploadFile(
  file: File,
  kind: "cover" | "video",
  onProgress: (loaded: number) => void,
  onXhr?: (xhr: XMLHttpRequest) => void,
  meta?: { dramaId?: string; episode?: number },
) {
  return new Promise<any>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    onXhr?.(xhr);
    xhr.open("POST", "/api/upload");
    xhr.setRequestHeader("X-Admin-Token", String(uni.getStorageSync("shortmax:admin:token") || ""));
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress(e.loaded);
    };
    xhr.onload = () => {
      if (xhr.status === 503 || xhr.status === 507) {
        reject(new Error(xhr.status === 507
          ? '服务器视频空间不足，请扩容后继续上传；当前集数已保留'
          : '视频存储暂未就绪，请稍后继续上传；当前集数已保留'));
        return;
      }
      try {
        const data = JSON.parse(xhr.responseText || "{}");
        if (xhr.status >= 200 && xhr.status < 300 && (data.url || data.skipped))
          resolve(data);
        else reject(new Error(data.error || "upload failed"));
      } catch {
        reject(new Error("upload failed"));
      }
    };
    xhr.onerror = () => reject(new Error("network"));
    xhr.onabort = () => reject(new Error("aborted"));
    const body = new FormData();
    body.append("type", kind);
    body.append("file", file);
    if (meta?.dramaId) body.append("dramaId", meta.dramaId);
    if (meta?.episode) body.append("episode", String(meta.episode));
    xhr.send(body);
  });
}
const dramas = store.dramas;
const keyword = ref("");
const status = ref<"all" | "online" | "offline">("all");
const category = ref("全部");
const adding = ref(false);
const uploading = ref({ cover: false, video: false });
const uploadProgress = ref(0);
const form = ref({
  title: "",
  category: "都市",
  episodeCount: 12,
  baseEarning: 0.5,
  cover: "/static/images/drama-1.jpg",
  coverName: "",
  videoUrl: "",
  videoName: "",
  isVipOnly: false,
});
watch(
  () => form.value.cover,
  (value) => {
    if (form.value.coverName) coverPreview.value = value;
  },
);
const statusFilters = [
  { value: "all", label: "全部" },
  { value: "online", label: "已上架" },
  { value: "offline", label: "已下架" },
] as const;
const categories = computed(() => [
  "全部",
  ...Array.from(new Set(dramas.map((x) => x.category))),
]);
const categoryOptions = computed(() =>
  Array.from(
    new Set([
      "都市",
      "古装",
      "玄幻",
      "悬疑",
      "言情",
      "家庭",
      "逆袭",
      ...dramas.map((x) => x.category),
    ]),
  ),
);
const online = computed(() => dramas.filter((x) => x.isPublished).length);
const offline = computed(() => dramas.length - online.value);
const filtered = computed(() =>
  dramas.filter(
    (x) =>
      (!keyword.value || x.title.includes(keyword.value.trim())) &&
      (status.value === "all" ||
        (status.value === "online" && x.isPublished) ||
        (status.value === "offline" && !x.isPublished)) &&
      (category.value === "全部" || x.category === category.value),
  ),
);
function toggle(d: Drama) {
  if (!can('admin.content.write')) return;
  store.setPublished(d.id, !d.isPublished);
  uni.showToast({
    title: d.isPublished ? "已上架" : "已下架",
    icon: "success",
  });
}
function removeDrama(d: Drama) {
  if (!can('admin.content.delete')) return;
  uni.showModal({
    title: "删除短剧",
    content: `确定删除《${d.title || "未命名短剧"}》吗？删除后 App 前台将不再显示，已上传文件也会清理。`,
    confirmText: "删除",
    confirmColor: "#c94f4f",
    success: (result) => {
      if (!result.confirm) return;
      const task = findTask(d.id);
      if (task) {
        task.status = "cancelled";
        task.xhr?.abort();
        uploadQueue.value = uploadQueue.value.filter(
          (item) => item.dramaId !== d.id,
        );
      }
      if (store.deleteDrama(d.id)) {
        void removeSavedUploadTask(d.id);
        void fetch("/api/drama-delete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ id: d.id }),
        });
        uni.showToast({ title: "已删除", icon: "success" });
      }
    },
  });
}
function batch(v: boolean) {
  if (!can('admin.content.write')) return;
  uni.showModal({
    title: v ? "批量上架" : "批量下架",
    content: "确认修改全部短剧状态吗？",
    success: (r) => {
      if (r.confirm) {
        store.setAllPublished(v);
        uni.showToast({ title: "操作成功", icon: "success" });
      }
    },
  });
}
function openAdd() {
  if (!can('admin.content.write')) return;
  form.value = {
    title: "",
    category: "都市",
    episodeCount: 12,
    baseEarning: 0.5,
    cover: "/static/images/drama-1.jpg",
    coverName: "",
    videoUrl: "",
    videoName: "",
    isVipOnly: false,
  };
  coverPreview.value = "";
  previewVisible.value = false;
  pendingSeries.value = null;
  adding.value = true;
}
function createUploadTask(
  dramaId: string,
  videos: File[],
  images: File[],
  drama?: Drama,
) {
  const completedIds = [
    ...(drama?.episodes?.map((episode) => episode.id) || []),
    ...(drama?.skippedEpisodeIds || []),
  ];
  const nextIndex = Math.max(0, ...completedIds);
  const sent = videos
    .slice(0, nextIndex)
    .reduce((sum, file) => sum + file.size, 0);
  const task = {
    id: `upload-${Date.now()}-${Math.random()}`,
    dramaId,
    title: drama?.title || form.value.title.trim() || "未命名短剧",
    category: drama?.category || form.value.category || "都市",
    baseEarning: drama?.baseEarning || Number(form.value.baseEarning) || 0.5,
    isVipOnly: drama?.isVipOnly ?? form.value.isVipOnly,
    cover: drama?.cover || form.value.cover,
    progress: drama?.uploadProgress || 0,
    status: "paused" as const,
    episodeCount: videos.length,
    current: Math.max(1, drama?.uploadCurrent || 1),
    episodes: drama?.episodes ? [...drama.episodes] : [],
    videos,
    images,
    nextIndex,
    sent,
    skipped: [],
    coverUploaded: Boolean(drama?.cover && drama.cover.startsWith("/uploads/")),
  };
  return task as UploadTask;
}
function queueSeriesUpload(videos: File[], images: File[]) {
  const pending = store.addPendingDrama({
    title: form.value.title.trim() || "未命名短剧",
    category: form.value.category || "都市",
    baseEarning: Number(form.value.baseEarning) || 0.5,
    isVipOnly: form.value.isVipOnly,
    cover: form.value.cover,
    episodeCount: videos.length,
  });
  const queued = createUploadTask(pending.id, videos, images, pending);
  queued.status = "queued";
  uploadQueue.value.push(queued);
  void saveUploadTask(queued);
  void processSeriesUpload(queued);
}
function updateTaskProgress(task: UploadTask, loaded = 0) {
  const total = task.videos.reduce((sum, file) => sum + file.size, 0);
  task.progress = total
    ? Math.min(99, Math.round(((task.sent + loaded) / total) * 100))
    : 0;
  store.updateUploadState(task.dramaId, {
    uploadStatus: task.status === "paused" ? "paused" : "updating",
    uploadProgress: task.progress,
    uploadCurrent: task.current,
    episodeCount: task.episodeCount,
  });
}
function wait(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
async function processSeriesUpload(task: UploadTask) {
  if (
    task.status === "cancelled" ||
    task.status === "completed" ||
    task.status === "uploading"
  )
    return;
  try {
    task.status = "uploading";
    void saveUploadTask(task);
    store.updateUploadState(
      task.dramaId,
      { uploadStatus: "updating", isPublished: true },
      true,
    );
    const limit = 5120;
    if (!task.coverUploaded && task.images.length) {
      const coverFile =
        task.images.find((f) => /cover|封面/i.test(f.name)) || task.images[0];
      let cd: any;
      for (let attempt = 0; attempt < 3; attempt++) {
        try {
          cd = await uploadFile(
            coverFile,
            "cover",
            () => {},
            (xhr) => (task.xhr = xhr),
            { dramaId: task.dramaId },
          );
          break;
        } catch (error) {
          task.xhr = undefined;
          if (attempt === 2) throw error;
          await wait(1000 * (attempt + 1));
        }
      }
      task.cover = cd.url;
      task.coverUploaded = true;
      task.xhr = undefined;
      void saveUploadTask(task);
      store.updateUploadState(task.dramaId, { cover: task.cover }, true);
    }
    for (let i = task.nextIndex; i < task.videos.length; i++) {
      if (task.status === "paused" || task.status === "cancelled") return;
      const file = task.videos[i];
      task.current = i + 1;
      if (file.size > limit * 1024 * 1024) {
        task.skipped = [...(task.skipped || []), i + 1];
        task.nextIndex = i + 1;
        updateTaskProgress(task);
        void saveUploadTask(task);
        continue;
      }
      updateTaskProgress(task);
      let data: any;
      let uploaded = false;
      for (let attempt = 0; attempt < 4; attempt++) {
        try {
          data = await uploadFile(
            file,
            "video",
            (loaded) => updateTaskProgress(task, loaded),
            (xhr) => (task.xhr = xhr),
            { dramaId: task.dramaId, episode: i + 1 },
          );
          uploaded = true;
          break;
        } catch (error) {
          task.xhr = undefined;
          if (task.status === "paused" || task.status === "cancelled") return;
          if (attempt === 3) {
            // Transport/storage failures are resumable, not corrupt episodes.
            // Keep nextIndex on this file instead of skipping the whole series.
            throw error;
          }
          await wait(1000 * Math.pow(2, attempt));
        }
      }
      if (!uploaded) continue;
      if (data?.skipped) {
        task.skipped = [...(task.skipped || []), i + 1];
        task.nextIndex = i + 1;
        task.xhr = undefined;
        updateTaskProgress(task);
        void saveUploadTask(task);
        continue;
      }
      task.xhr = undefined;
      task.sent += file.size;
      task.nextIndex = i + 1;
      task.episodes.push({
        id: i + 1,
        title: `第${i + 1}集`,
        duration: "00:30",
        url: data.url,
      });
      const drama = dramas.find((item) => item.id === task.dramaId);
      if (drama) drama.episodes = [...task.episodes];
      updateTaskProgress(task);
      void saveUploadTask(task);
      store.updateUploadState(
        task.dramaId,
        {
          uploadProgress: task.progress,
          uploadCurrent: Math.min(i + 2, task.episodeCount),
        },
        true,
      );
    }
    store.completeDrama(
      task.dramaId,
      task.episodes,
      task.cover,
      task.episodeCount,
      task.skipped || [],
    );
    task.progress = 100;
    task.status = "completed";
    void removeSavedUploadTask(task.dramaId);
    if (task.skipped?.length)
      uni.showToast({
        title: `已跳过${task.skipped.length}个问题文件，其余已上传`,
        icon: "none",
      });
  } catch (error) {
    if (task.status === "paused" || task.status === "cancelled") return;
    task.status = "failed";
    task.error =
      error instanceof Error && error.message === "size"
        ? "文件超过5GB或格式不支持"
        : error instanceof Error ? error.message : "上传失败，请点击继续上传重试";
    updateTaskProgress(task);
    uni.showToast({ title: task.error, icon: "none", duration: 5000 });
    void saveUploadTask(task);
    store.updateUploadState(
      task.dramaId,
      {
        uploadStatus: "failed",
        isPublished: false,
        uploadCurrent: task.current,
        uploadProgress: task.progress,
      },
      true,
    );
  }
}
function findTask(dramaId: string) {
  return uploadQueue.value.find((task) => task.dramaId === dramaId);
}
function pauseUpload(dramaId: string) {
  const task = findTask(dramaId);
  if (task) {
    task.status = "paused";
    task.xhr?.abort();
    void saveUploadTask(task);
    store.updateUploadState(
      dramaId,
      {
        uploadStatus: "paused",
        uploadProgress: task.progress,
        uploadCurrent: task.current,
      },
      true,
    );
  } else {
    store.updateUploadState(dramaId, { uploadStatus: "paused" }, true);
  }
  uni.showToast({ title: "上传已暂停，可直接继续", icon: "none" });
}
async function startUpload(dramaId: string) {
  if (!can('admin.content.write')) return;
  await restoreUploadQueue();
  const task = findTask(dramaId);
  if (task) {
    if (task.status === "uploading") return;
    task.status = "queued";
    void saveUploadTask(task);
    store.updateUploadState(
      dramaId,
      { uploadStatus: "updating", isPublished: true },
      true,
    );
    void processSeriesUpload(task);
    return;
  }
  try {
    const response = await fetch("/api/drama-retry", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: dramaId }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "retry failed");
    await store.syncServerState();
    if (!data.complete) {
      // A previous buggy version could delete the browser's persisted File
      // handles after prematurely marking a partial upload complete. Browsers
      // cannot recreate those handles without one folder selection.
      resumeExistingId.value = dramaId;
      uni.showToast({
        title: "请选择原48集文件夹，将从断点继续",
        icon: "none",
      });
      openNativePicker("video");
      return;
    }
    uni.showToast({
      title: "已恢复完成",
      icon: "success",
    });
  } catch {
    uni.showToast({ title: "重试失败，请稍后再试", icon: "none" });
  }
}
function cancelUpload(dramaId: string) {
  const task = findTask(dramaId);
  uni.showModal({
    title: "取消上传",
    content: "确定取消这部短剧的上传任务吗？已成功上传的分集将保留在服务器。",
    confirmText: "取消上传",
    confirmColor: "#c94f4f",
    success: (result) => {
      if (!result.confirm) return;
      if (task) {
        task.status = "cancelled";
        task.xhr?.abort();
      }
      void removeSavedUploadTask(dramaId);
      store.updateUploadState(
        dramaId,
        { uploadStatus: "cancelled", isPublished: false },
        true,
      );
      uni.showToast({ title: "已取消上传", icon: "success" });
    },
  });
}
function statusText(d: Drama) {
  if (d.uploadStatus === "updating") return "上传中";
  if (d.uploadStatus === "paused") return "已暂停";
  if (d.uploadStatus === "cancelled") return "已取消";
  if (d.uploadStatus === "failed") return "上传失败";
  return d.isPublished ? "已上架" : "已下架";
}
function statusClass(d: Drama) {
  if (d.uploadStatus === "updating") return "uploading";
  if (d.uploadStatus === "paused") return "paused";
  if (d.uploadStatus === "cancelled" || d.uploadStatus === "failed")
    return "failed";
  return d.isPublished ? "on" : "off";
}
function saveAndQueue() {
  if (!can('admin.content.write')) return;
  if (!form.value.title.trim()) {
    uni.showToast({ title: "请填写剧名", icon: "none" });
    return;
  }
  if (pendingSeries.value) {
    const p = pendingSeries.value;
    pendingSeries.value = null;
    adding.value = false;
    uploading.value.video = false;
    queueSeriesUpload(p.videos, p.images);
    uni.showToast({ title: "已保存，上传在后台进行", icon: "success" });
    return;
  }
  submitAdd();
}
async function handlePick(kind: "cover" | "video", event: Event) {
  const input = event.target as HTMLInputElement;
  const files = Array.from(input.files || []);
  const file = files[0];
  if (!file) return;
  const isVideo = kind === "video";
  const limit = isVideo ? 5120 : 10;
  if (!isVideo && file.size > limit * 1024 * 1024) {
    uni.showToast({ title: `文件不能超过${limit}MB`, icon: "none" });
    return;
  }
  uploading.value[kind] = true;
  uploadProgress.value = 0;
  try {
    if (kind === "cover") {
      if (!file.type.startsWith("image/")) throw new Error("image");
      form.value.coverName = file.name;
      const data = await uploadFile(file, "cover", (loaded) => {
        uploadProgress.value = Math.round((loaded / file.size) * 100);
      });
      form.value.cover = data.url;
      uni.showToast({ title: "封面上传成功", icon: "success" });
    } else {
      const images = files.filter(
        (f) =>
          f.type.startsWith("image/") || /\.(jpg|jpeg|png|webp)$/i.test(f.name),
      );
      const videos = files
        .filter(
          (f) =>
            f.type.startsWith("video/") ||
            /\.(mp4|m4v|mov|webm|mkv|avi)$/i.test(f.name),
        )
        .sort((a, b) =>
          a.name.localeCompare(b.name, undefined, { numeric: true }),
        );
      if (!videos.length) throw new Error("video");
      if (!form.value.title.trim()) {
        const raw = (videos[0] as any).webkitRelativePath || videos[0].name;
        form.value.title =
          raw
            .split("/")
            .slice(-2, -1)[0]
            .replace(/[_-]?第?\d+集?.*$/, "") ||
          raw
            .split("/")
            .pop()
            ?.replace(/\.[^.]+$/, "") ||
          "";
      }
      form.value.videoName =
        videos.length === 1 ? videos[0].name : `已选择 ${videos.length} 集`;
      form.value.episodeCount = videos.length;
      if (images.length) {
        const cover =
          images.find((f) => /cover|封面/i.test(f.name)) || images[0];
        const cd = await uploadFile(cover, "cover", () => {});
        form.value.cover = cd.url;
        form.value.coverName = cover.name;
      }
      const episodes = [];
      const total = videos.reduce((sum, f) => sum + f.size, 0);
      let sent = 0;
      for (let i = 0; i < videos.length; i++) {
        const f = videos[i];
        if (f.size > limit * 1024 * 1024) throw new Error("size");
        const data = await uploadFile(f, "video", (loaded) => {
          uploadProgress.value = Math.round(((sent + loaded) / total) * 100);
        });
        sent += f.size;
        uploadProgress.value = Math.round((sent / total) * 100);
        episodes.push({
          id: i + 1,
          title: `第${i + 1}集`,
          duration: "00:30",
          url: data.url,
        });
      }
      (form.value as any).episodes = episodes;
      form.value.videoUrl = episodes[0]?.url || "";
      uni.showToast({
        title: `已识别并上传${episodes.length}集`,
        icon: "success",
      });
    }
  } catch (error) {
    if (kind === "cover") form.value.coverName = "";
    else form.value.videoName = "";
    uni.showToast({ title: error instanceof Error ? error.message : "上传失败，请稍后继续上传", icon: "none", duration: 5000 });
  } finally {
    uploading.value[kind] = false;
    input.value = "";
  }
}
function submitAdd() {
  if (!can('admin.content.write')) return;
  const episodes = (form.value as any).episodes;
  if (!form.value.title.trim()) {
    uni.showToast({ title: "请填写剧名", icon: "none" });
    return;
  }
  if (
    !episodes?.length ||
    episodes.some(
      (item: any) => !item.url || item.url.includes("/static/videos/demo.mp4"),
    )
  ) {
    uni.showToast({
      title: "请先完整上传视频，不能使用演示内容",
      icon: "none",
    });
    return;
  }
  store.addDrama({ ...form.value, title: form.value.title.trim(), episodes });
  adding.value = false;
  uni.showToast({ title: "短剧创建成功，已使用真实视频", icon: "success" });
}
// Older queue records may already be marked failed before the tolerant
// uploader is loaded. Automatically retry those records after refresh;
// cancelled tasks remain cancelled.
function autoResumeFailedTasks() {
  if (!can('admin.content.write')) return;
  for (const task of uploadQueue.value) {
    if (task.status === "paused" && task.error) {
      task.status = "queued";
      void saveUploadTask(task);
      store.updateUploadState(
        task.dramaId,
        { uploadStatus: "updating", isPublished: true },
        true,
      );
      void processSeriesUpload(task);
    }
  }
}
onShow(() => void autoResumeFailedTasks());
setTimeout(autoResumeFailedTasks, 1500);
</script>
<style scoped lang="scss">
.category-select {
  display: block;
  width: 100%;
  height: 38px;
  box-sizing: border-box;
  margin-top: 7px;
  padding: 0 10px;
  border: 1px solid #dfe4eb;
  border-radius: 5px;
  background: #fff;
  color: #586578;
  font-size: 12px;
  outline: none;
}
.category-select:focus {
  border-color: #d9a832;
  box-shadow: 0 0 0 3px rgba(217, 168, 50, 0.12);
}
.actions button.delete {
  border-color: #edc8c4;
  background: #fff5f4;
  color: #c94f4f;
}
</style>
<style scoped lang="scss">
.title {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  margin-bottom: 24px;
}
.title h1 {
  font-size: 26px;
  margin: 0;
}
.title p {
  font-size: 13px;
  color: #8b96a6;
}
.title-actions {
  display: flex;
  gap: 10px;
}
.title-actions button,
.actions button {
  height: 34px;
  padding: 0 13px;
  border: 1px solid #d9b45a;
  border-radius: 5px;
  background: #fffaf0;
  color: #a67812;
  font-size: 12px;
}
.title-actions .primary,
.dialog-actions .primary {
  background: #d9a832;
  color: #2a1c00;
  border-color: #d9a832;
}
.title-actions .danger,
.actions button.down,
.actions button.cancel {
  border-color: #edc8c4;
  background: #fff8f7;
  color: #c35e58;
}
.actions button.resume {
  border-color: #a7d8bd;
  background: #effaf4;
  color: #248656;
}
.panel {
  background: #fff;
  border: 1px solid #e6eaf0;
  border-radius: 8px;
  overflow: hidden;
}
.filters {
  display: flex;
  align-items: center;
  gap: 22px;
  flex-wrap: wrap;
  padding: 20px 25px;
  border-bottom: 1px solid #edf0f4;
  color: #8b96a6;
  font-size: 12px;
}
.filters text.active {
  color: #b17f17;
  font-weight: 600;
}
.search {
  height: 36px;
  width: 230px;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 12px;
  border: 1px solid #dfe4eb;
  border-radius: 5px;
}
.search input {
  flex: 1;
  font-size: 12px;
}
.table-head,
.row {
  display: grid;
  grid-template-columns: minmax(220px, 2fr) 0.65fr 0.55fr 1.2fr 0.7fr 0.7fr 1.45fr;
  gap: 15px;
  align-items: center;
  padding: 0 22px;
}
.table-head {
  height: 42px;
  background: #fafbfc;
  color: #97a0ad;
  font-size: 11px;
}
.row {
  min-height: 86px;
  border-top: 1px solid #edf0f4;
  color: #586578;
  font-size: 12px;
}
.drama {
  display: flex;
  align-items: center;
  gap: 12px;
}
.drama image {
  width: 42px;
  height: 56px;
  border-radius: 5px;
}
.drama b,
.drama small {
  display: block;
}
.drama b {
  color: #253247;
  font-size: 13px;
}
.drama small {
  color: #a1aab6;
  font-size: 10px;
  margin-top: 6px;
}
.earning {
  color: #b07d12;
}
.row > text > i {
  font-style: normal;
  padding: 5px 9px;
  border-radius: 12px;
  font-size: 10px;
}
.row i.on {
  color: #1d9e5c;
  background: #e8f8ef;
}
.row i.off {
  color: #c35e58;
  background: #fff0ef;
}
.row i.uploading {
  color: #986b05;
  background: #fff5d8;
}
.row i.paused {
  color: #617087;
  background: #edf1f6;
}
.row i.failed {
  color: #c35e58;
  background: #fff0ef;
}
.row-progress > view {
  height: 7px;
  overflow: hidden;
  border-radius: 8px;
  background: #e9edf2;
}
.row-progress > view i {
  display: block;
  height: 100%;
  padding: 0;
  border-radius: 8px;
  background: linear-gradient(90deg, #d6a326, #efc657);
  transition: width 0.2s;
}
.row-progress small {
  display: block;
  margin-top: 7px;
  color: #8792a3;
  font-size: 10px;
  white-space: nowrap;
}
.actions {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.actions button {
  height: 29px;
  padding: 0 9px;
}
.empty {
  text-align: center;
  padding: 50px;
  color: #9aa3ae;
}
.mask {
  position: fixed;
  inset: 0;
  z-index: 20;
  background: rgba(15, 23, 42, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
}
.dialog {
  width: 460px;
  max-width: calc(100vw - 32px);
  background: #fff;
  border-radius: 10px;
  padding: 24px;
  box-shadow: 0 18px 50px rgba(15, 23, 42, 0.2);
}
.dialog-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.dialog-head h2 {
  margin: 0;
  color: #253247;
  font-size: 19px;
}
.dialog-head text {
  font-size: 25px;
  color: #9aa4b2;
}
.form {
  padding-top: 18px;
}
.form label {
  display: block;
  color: #647184;
  font-size: 12px;
  margin-bottom: 14px;
}
.form input {
  display: block;
  width: 100%;
  height: 38px;
  box-sizing: border-box;
  margin-top: 7px;
  padding: 0 10px;
  border: 1px solid #dfe4eb;
  border-radius: 5px;
  font-size: 12px;
}
.file-input {
  display: none !important;
}
.form-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}
.upload-line {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 7px;
}
.upload-line button {
  height: 34px;
  padding: 0 14px;
  border: 1px solid #d9b45a;
  border-radius: 5px;
  background: #fffaf0;
  color: #a67812;
  font-size: 12px;
}
.upload-line text {
  color: #9aa4b2;
  font-size: 11px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.check {
  display: flex !important;
  align-items: center;
  gap: 7px;
}
.check checkbox {
  transform: scale(0.8);
}
.dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 8px;
}
.dialog-actions button {
  height: 36px;
  padding: 0 18px;
  border: 1px solid #d9e0e8;
  border-radius: 5px;
  background: #fff;
  color: #647184;
  font-size: 12px;
}
@media (max-width: 900px) {
  .table-head,
  .row {
    grid-template-columns: minmax(190px, 1.7fr) 0.7fr 1fr 1fr;
  }
  .table-head > :nth-child(2),
  .row > :nth-child(2),
  .table-head > :nth-child(3),
  .row > :nth-child(3),
  .table-head > :nth-child(5),
  .row > :nth-child(5) {
    display: none;
  }
}
@media (max-width: 700px) {
  .title {
    align-items: flex-start;
    flex-direction: column;
    gap: 15px;
  }
  .table-head {
    display: none;
  }
  .row {
    grid-template-columns: minmax(170px, 1fr) 110px;
    padding: 14px;
    gap: 10px;
  }
  .row > :nth-child(2),
  .row > :nth-child(3),
  .row > :nth-child(5),
  .row > :nth-child(6) {
    display: none;
  }
  .row > :nth-child(4) {
    grid-column: 1/2;
  }
  .row > :nth-child(7) {
    grid-column: 2;
    grid-row: 1/3;
  }
  .filters {
    padding: 15px;
    gap: 15px;
  }
  .form-row {
    grid-template-columns: 1fr;
  }
}
</style>
<style scoped lang="scss">
.upload-progress {
  height: 8px;
  margin-top: 8px;
  border-radius: 8px;
  background: #edf0f4;
  position: relative;
  overflow: hidden;
}
.upload-progress i {
  display: block;
  height: 100%;
  background: linear-gradient(90deg, #d9a832, #f3c85c);
  transition: width 0.2s;
}
.upload-progress span {
  position: absolute;
  right: 0;
  top: 12px;
  color: #a67812;
  font-size: 11px;
}
.cover-thumb {
  width: 44px;
  height: 56px;
  border-radius: 5px;
  object-fit: cover;
  cursor: zoom-in;
  border: 1px solid #ead39a;
}
.preview-mask {
  position: fixed;
  inset: 0;
  z-index: 40;
  background: rgba(8, 15, 30, 0.82);
  display: flex;
  align-items: center;
  justify-content: center;
}
.preview-image {
  max-width: 88vw;
  max-height: 88vh;
  border-radius: 8px;
  box-shadow: 0 18px 60px rgba(0, 0, 0, 0.4);
  cursor: zoom-out;
}
.preview-close {
  position: absolute;
  right: 28px;
  top: 18px;
  color: white;
  font-size: 34px;
  cursor: pointer;
}
</style>
