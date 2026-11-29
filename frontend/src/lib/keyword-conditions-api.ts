import { cachedRead, invalidateQueries } from "@/lib/query-cache";
import { request } from "@/lib/auth-api";
import { withChatToken } from "@/lib/chat-api";
import { normalizePostFilters, type PostFilters } from "@/lib/post-filters";

export type KeywordCondition = {
  id: string;
  post_type: "LOST" | "FOUND";
  version: number;
  conditions: PostFilters;
  created_at: string;
};
export type KeywordConditionPage = {
  items: KeywordCondition[];
  total: number;
  limit: number;
  offset: number;
};
const root = "/users/me/keyword-conditions";

export const keywordConditionsApi = {
  save: (post_type: "LOST" | "FOUND", conditions: PostFilters) =>
    withChatToken(async (token) => {
      const result = await request<KeywordCondition>(
        root,
        { post_type, conditions: normalizePostFilters(conditions) },
        token,
      );
      invalidateQueries("keywords:");
      return result;
    }),
  list: (offset = 0) =>
    withChatToken((token) =>
      cachedRead(`keywords:${token}:${offset}`, 30000, () =>
        request<KeywordConditionPage>(
          `${root}?offset=${offset}`,
          undefined,
          token,
        ),
      ),
    ),
};
