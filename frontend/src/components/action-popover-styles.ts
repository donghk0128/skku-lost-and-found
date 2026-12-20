import { StyleSheet } from "react-native";
import { Fonts } from "@/constants/theme";

export const actionPopoverMaxWidth = 264;
export const actionPopoverOffset = 8;

export const actionPopoverStyles = StyleSheet.create({
  card: {
    position: "absolute",
    paddingVertical: 5,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: "#E1E4E8",
    backgroundColor: "white",
    shadowColor: "#000",
    shadowOffset: { width: 0, height: 3 },
    shadowOpacity: 0.08,
    shadowRadius: 10,
    elevation: 5,
  },
  item: {
    minHeight: 56,
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    paddingHorizontal: 18,
    paddingVertical: 12,
    borderRadius: 12,
    marginHorizontal: 4,
  },
  itemPressed: { backgroundColor: "#F3F5F4" },
  text: {
    flexShrink: 1,
    color: "#222",
    fontSize: 15,
    lineHeight: 22,
    fontFamily: Fonts.pretendardMedium,
  },
});
