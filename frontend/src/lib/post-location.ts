import type { Post } from "./posts-api";

/** The API localizes only canonical names; user-entered location details stay intact. */
export function postLocationText(
  post: Pick<Post, "locations" | "location_text">,
  locale: "ko" | "en",
  separator = "\n",
): string | null {
  if (!post.locations?.length) return post.location_text;
  return (
    post.locations
      .map(
        (location, index) =>
          (locale === "en"
            ? location.display_text_en
            : location.display_text) ??
          location.display_text ??
          (index === 0 ? post.location_text : location.location_text),
      )
      .filter(Boolean)
      .join(separator) || null
  );
}
