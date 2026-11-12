import { defineStore } from "pinia";
import { can } from '../utils/access';
import { ref, watch } from "vue";
import { importedDramasWithUploads } from "../utils/mock";

export interface Episode {
  id: number;
  title: string;
  duration: string;
  url: string;
}
export type UploadStatus =
  | "updating"
  | "paused"
  | "cancelled"
  | "failed"
  | "ready";
export interface Drama {
  id: string;
  title: string;
  cover: string;
  category: string;
  views: string;
  baseEarning: number;
  isVipOnly: boolean;
  isPublished: boolean;
  description: string;
  tags: string[];
  episodes: Episode[];
  episodeCount?: number;
  sourceEpisodeCount?: number;
  playableEpisodeCount?: number;
  skippedEpisodeIds?: number[];
  uploadProgress?: number;
  uploadCurrent?: number;
  uploadStatus?: UploadStatus;
}

const STORAGE_KEY = "shortmax:drama:v6";

export const useDramaStore = defineStore("drama", () => {
  const saved = (uni.getStorageSync(STORAGE_KEY) || {}) as {
    dramas?: Drama[];
    deletedIds?: string[];
  };
  const deletedIds = ref<string[]>(saved.deletedIds || []);
  // Never keep a locally-created drama that only contains the old demo video.
  // Those records make the app show unrelated footage while the admin page still reports a count.
  const cleanSaved = (saved.dramas || []).filter((item) => {
    if (!item.id.startsWith("D")) return true;
    // Pending upload records must survive a refresh even when they are paused,
    // cancelled, or failed so the admin can resume, inspect, or delete them.
    if (item.uploadStatus && item.uploadStatus !== "ready") return true;
    return (
      item.episodes?.length > 0 &&
      item.episodes.every(
        (ep) => ep.url && !ep.url.includes("/static/videos/demo.mp4"),
      )
    );
  });
  const imported = importedDramasWithUploads.filter(
    (item) => !deletedIds.value.includes(item.id),
  );
  const source = cleanSaved.length
    ? [
        ...cleanSaved,
        ...imported.filter(
          (item) => !cleanSaved.some((savedItem) => savedItem.id === item.id),
        ),
      ]
    : [...imported];
  const initial = source.map((item) => ({
    ...item,
    isPublished: item.isPublished !== false,
  }));
  const dramas = ref<Drama[]>(initial);
  const activeCategory = ref("热门");
  const current = ref<Drama>(dramas.value[0]);
  let localRevision = 0;
  function touch() {
    localRevision += 1;
  }
  async function pushServerState() {
    if (!can('admin.content.write')) return;
    try {
      await fetch("/api/drama-state", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dramas: dramas.value,
          deletedIds: deletedIds.value,
        }),
      });
    } catch {
      /* Local state remains available while offline. */
    }
  }
  async function syncServerState() {
    const requestedRevision = localRevision;
    try {
      const response = await fetch("/api/drama-state", { cache: "no-store" });
      const state = (await response.json()) as {
        dramas?: Drama[];
        deletedIds?: string[];
      };
      if (localRevision !== requestedRevision) {
        await pushServerState();
        return;
      }
      // An empty array is a valid server state: it means every drama was
      // removed or is currently unpublished. Only an absent `dramas` field
      // indicates that the server has never been initialized.
      if (response.ok && Array.isArray(state.dramas)) {
        // Keep the reactive array identity stable. Several mounted admin views
        // retain this array, so replacing it leaves those views on stale data.
        dramas.value.splice(0, dramas.value.length, ...state.dramas);
        deletedIds.value = state.deletedIds || [];
        current.value =
          dramas.value.find((item) => item.id === current.value?.id) ||
          dramas.value[0];
      } else if (response.ok) await pushServerState();
    } catch {
      /* Fall back to local storage when the server is unavailable. */
    }
  }
  function selectDrama(id: string) {
    current.value =
      dramas.value.find((item) => item.id === id) || dramas.value[0];
  }
  function setPublished(id: string, published: boolean) {
    if (!can('admin.content.write')) return;
    const item = dramas.value.find((drama) => drama.id === id);
    if (item) {
      item.isPublished = published;
      touch();
      void pushServerState();
    }
  }
  function setAllPublished(published: boolean) {
    if (!can('admin.content.write')) return;
    dramas.value.forEach((item) => {
      item.isPublished = published;
    });
    touch();
    void pushServerState();
  }
  function deleteDrama(id: string) {
    if (!can('admin.content.delete')) return false;
    const index = dramas.value.findIndex((item) => item.id === id);
    if (index < 0) return false;
    dramas.value.splice(index, 1);
    if (!deletedIds.value.includes(id)) deletedIds.value.push(id);
    if (current.value?.id === id && dramas.value.length)
      current.value = dramas.value[0];
    touch();
    void pushServerState();
    return true;
  }
  function addDrama(
    input: Pick<
      Drama,
      "title" | "category" | "baseEarning" | "cover" | "isVipOnly"
    > & { episodeCount: number; videoUrl?: string; episodes?: Episode[] },
  ) {
    const id = `D${Date.now()}`;
    const count = Math.max(1, Math.floor(input.episodeCount || 1));
    const drama: Drama = {
      id,
      title: input.title,
      category: input.category || "都市",
      cover: input.cover || "/static/images/drama-1.jpg",
      views: "0",
      baseEarning: Number(input.baseEarning) || 0.5,
      isVipOnly: input.isVipOnly,
      isPublished: Boolean(input.episodes?.length),
      uploadStatus: input.episodes?.length ? "ready" : "updating",
      description: "精彩短剧内容，敬请期待。",
      tags: [input.category || "都市"],
      episodes: input.episodes?.length ? input.episodes : [],
      episodeCount: count,
      sourceEpisodeCount: count,
      playableEpisodeCount: input.episodes?.length || 0,
      uploadProgress: input.episodes?.length ? 100 : 0,
      uploadCurrent: input.episodes?.length || 0,
    };
    dramas.value.unshift(drama);
    touch();
    void pushServerState();
    return drama;
  }
  function addPendingDrama(
    input: Pick<
      Drama,
      "title" | "category" | "baseEarning" | "cover" | "isVipOnly"
    > & { episodeCount: number },
  ) {
    const id = `D${Date.now()}`;
    const drama: Drama = {
      id,
      title: input.title,
      category: input.category || "都市",
      cover: input.cover || "/static/images/drama-1.jpg",
      views: "0",
      baseEarning: Number(input.baseEarning) || 0.5,
      isVipOnly: input.isVipOnly,
      isPublished: true,
      uploadStatus: "updating",
      uploadProgress: 0,
      uploadCurrent: 1,
      episodeCount: input.episodeCount,
      sourceEpisodeCount: input.episodeCount,
      playableEpisodeCount: 0,
      description: "视频上传中，完成后即可观看。",
      tags: [input.category || "都市"],
      episodes: [],
    };
    dramas.value.unshift(drama);
    touch();
    void pushServerState();
    return drama;
  }
  function updateUploadState(
    id: string,
    patch: Partial<
      Pick<
        Drama,
        | "uploadStatus"
        | "uploadProgress"
        | "uploadCurrent"
        | "episodeCount"
        | "sourceEpisodeCount"
        | "playableEpisodeCount"
        | "skippedEpisodeIds"
        | "isPublished"
        | "cover"
      >
    >,
    sync = false,
  ) {
    const drama = dramas.value.find((item) => item.id === id);
    if (!drama) return;
    Object.assign(drama, patch);
    touch();
    if (sync) void pushServerState();
  }
  function completeDrama(
    id: string,
    episodes: Episode[],
    cover?: string,
    sourceEpisodeCount?: number,
    skippedEpisodeIds: number[] = [],
  ) {
    const drama = dramas.value.find((item) => item.id === id);
    if (drama) {
      const original = Math.max(
        sourceEpisodeCount ||
          drama.sourceEpisodeCount ||
          drama.episodeCount ||
          episodes.length,
        episodes.length,
      );
      drama.episodes = episodes;
      drama.episodeCount = original;
      drama.sourceEpisodeCount = original;
      drama.playableEpisodeCount = episodes.length;
      drama.skippedEpisodeIds = [...skippedEpisodeIds];
      drama.uploadCurrent = original;
      drama.uploadProgress = 100;
      drama.cover = cover || drama.cover;
      drama.isPublished = true;
      drama.uploadStatus = "ready";
      drama.description = skippedEpisodeIds.length
        ? `已跳过${skippedEpisodeIds.length}个问题文件，其余${episodes.length}集可正常播放。`
        : "精彩短剧内容，敬请观看。";
      touch();
      void pushServerState();
    }
  }
  watch(
    [dramas, deletedIds],
    () =>
      uni.setStorageSync(STORAGE_KEY, {
        dramas: dramas.value,
        deletedIds: deletedIds.value,
      }),
    { deep: true },
  );
  void syncServerState();
  return {
    dramas,
    activeCategory,
    current,
    syncServerState,
    selectDrama,
    setPublished,
    setAllPublished,
    deleteDrama,
    addDrama,
    addPendingDrama,
    updateUploadState,
    completeDrama,
  };
});
