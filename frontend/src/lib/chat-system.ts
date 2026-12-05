export function chatSystemMessageText(code: string | null, locale: "ko" | "en", name?: string): string {
  if (locale === "ko") {
    switch (code) {
      case "RETURN_REQUESTED": return "반환 완료를 요청했어요.";
      case "RETURN_APPROVAL_SENT": return "반환 완료를 승인했어요.";
      case "RETURN_APPROVED": return "반환 완료 요청이 승인되었습니다.";
      case "RETURN_REJECTED": return "반환 완료 요청이 거절되었습니다.";
      case "RETURN_CANCELLED": return "반환 완료 요청이 취소되었습니다.";
      case "USER_LEFT": return name ? `${name}님이 채팅방을 나갔습니다.` : "상대방이 채팅방을 나갔습니다.";
      default: return "채팅 상태가 변경되었습니다.";
    }
  }
  switch (code) {
    case "RETURN_REQUESTED": return "Requested return completion.";
    case "RETURN_APPROVAL_SENT": return "Approved return completion.";
    case "RETURN_APPROVED": return "The return request was approved.";
    case "RETURN_REJECTED": return "The return request was declined.";
    case "RETURN_CANCELLED": return "The return request was cancelled.";
    case "USER_LEFT": return name ? `${name} left the chat.` : "The other person left the chat.";
    default: return "The chat status changed.";
  }
}
