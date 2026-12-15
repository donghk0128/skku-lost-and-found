import {
  cachedRead,
  afterPostMutation,
  invalidateQueries,
} from "@/lib/query-cache";
import { Platform } from "react-native";
import { File } from "expo-file-system";
import type { ImagePickerAsset } from "expo-image-picker";
import { baseUrl, request, ApiError } from "@/lib/auth-api";
import { t } from "@/i18n";
import type { PostLocationInput } from "@/lib/location-entries";
import { postFiltersQuery, type PostFilters } from "@/lib/post-filters";

export type Post = {
  id: string;
  author_id: string;
  /** Optional while a client is connected to a pre-nickname backend deployment. */
  author_nickname?: string;
  post_type: "LOST" | "FOUND";
  title: string;
  description: string;
  category_id: number | null;
  status: "OPEN" | "COMPLETED";
  creation_method: "MANUAL" | "AI_ASSISTED";
  created_at: string;
  item_name: string | null;
  location_text: string | null;
  latitude: number | null;
  longitude: number | null;
  locations?: (PostLocationInput & {
    position: number;
    display_text?: string | null;
    display_text_en?: string | null;
  })[];
  event_start_at: string | null;
  event_end_at: string | null;
};
export type Category = { id: number; name: string; code: string };
export type LocationOption = {
  id: string;
  campus: "HSSC" | "NSC" | null;
  building_number: string | null;
  name: string;
  aliases: string[];
};
export type RecommendationReason =
  | "NEARBY_LOCATION"
  | "OVERLAPPING_TIME"
  | "SAME_CATEGORY"
  | "SIMILAR_MEANING";
export type RankedCandidate = {
  post: Post;
  rank: number;
  score: number;
  rule_score: number;
  semantic_score: number | null;
  reasons: RecommendationReason[];
};
export type PostImageAsset = Pick<ImagePickerAsset, "uri"> &
  Partial<
    Pick<ImagePickerAsset, "file" | "fileName" | "fileSize" | "mimeType">
  >;
export type CreatePost = {
  post_type: "LOST" | "FOUND";
  title: string;
  description: string;
  category_id?: number;
  location_text?: string;
  item_name?: string;
  event_start_at?: string;
  event_end_at?: string;
  latitude?: number;
  longitude?: number;
  locations?: PostLocationInput[];
};
export type UpdatePost = {
  title: string;
  description: string;
  category_id: number | null;
  location_text?: string | null;
  event_start_at: string | null;
  event_end_at: string | null;
  latitude?: number | null;
  longitude?: number | null;
  locations?: PostLocationInput[];
};
export const postsApi = {
  limits: () => request<{ max_locations: number }>("/posts/limits"),
  locationOptions: (locale: "ko" | "en") =>
    cachedRead(`location-options:${locale}`, 60 * 60 * 1000, () =>
      request<LocationOption[]>(`/posts/location-options?locale=${locale}`),
    ),
  update: (id: string, body: UpdatePost, token: string) =>
    afterPostMutation(() =>
      request<Post>(`/posts/${id}`, body, token, "PATCH"),
    ),
  delete: (id: string, token: string) =>
    afterPostMutation(() =>
      request<void>(`/posts/${id}`, undefined, token, "DELETE"),
    ),
  detail: (id: string) =>
    cachedRead(`post:detail:${id}`, 15000, () => request<Post>(`/posts/${id}`)),
  recommendations: (id: string) =>
    request<{ items: { post: Post; score: number }[] }>(
      `/posts/${id}/recommendations?limit=5`,
    ),
  create: (body: CreatePost, token: string) =>
    afterPostMutation(() => request<Post>("/posts", body, token)),
  createAiAssisted: (body: CreatePost, token: string) =>
    afterPostMutation(() => request<Post>("/posts/ai-assisted", body, token)),
  upload: async (id: string, asset: PostImageAsset, token: string) => {
    const form = new FormData();
    if (Platform.OS === "web") {
      const file = asset.file ?? (await (await fetch(asset.uri)).blob());
      form.append("file", file, asset.fileName ?? "photo.jpg");
    } else {
      // Expo File implements bytes(), which SDK 57 fetch reads directly.
      // Do not construct an RN Blob from ArrayBuffer: iOS does not support it.
      form.append("file", new File(asset.uri));
    }
    const response = await fetch(`${baseUrl}/posts/${id}/images`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: form,
    });
    if (!response.ok) {
      const data = await response.json().catch(() => null);
      throw new ApiError(
        response.status,
        data?.error?.message ?? t("api.photoUploadFailed"),
      );
    }
    invalidateQueries(`post:images:${id}`);
  },
  list: (type: "LOST" | "FOUND", filters: PostFilters, offset: number) => {
    const query = postFiltersQuery(filters);
    query.set("post_type", type);
    query.set("limit", "20");
    query.set("offset", String(offset));
    return request<{ items: Post[]; total: number }>(`/posts?${query}`);
  },
  mine: (type: "LOST" | "FOUND", token: string) =>
    cachedRead(`account:sources:${token}:${type}`, 20000, () =>
      request<{ items: Post[]; total: number }>(
        `/posts/mine?post_type=${type}&limit=100`,
        undefined,
        token,
      ),
    ),
  rankedCandidates: (
    sourcePostId: string,
    filters: PostFilters,
    offset: number,
    token: string,
  ) => {
    const query = postFiltersQuery(filters);
    query.set("limit", "20");
    query.set("offset", String(offset));
    return request<{
      source_post_id: string;
      run_id: string;
      algorithm_version: string;
      items: RankedCandidate[];
      total: number;
    }>(`/posts/${sourcePostId}/ranked-candidates?${query}`, undefined, token);
  },
  categories: () =>
    cachedRead("categories", 600000, () => request<Category[]>("/categories")),
  images: (id: string) =>
    cachedRead(`post:images:${id}`, 60000, () =>
      request<{ content_url: string }[]>(`/posts/${id}/images`),
    ),
};
export function imageUrl(path: string) {
  return new URL(path, `${baseUrl}/`).toString();
}
