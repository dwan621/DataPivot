import type { ThemeConfig } from "antd";

export const theme: ThemeConfig = {
  token: {
    colorPrimary: "#0F6B5C",
    colorSuccess: "#2E9E6B",
    colorWarning: "#D98E04",
    colorError: "#C7453B",
    borderRadius: 6,
    fontFamily:
      '"Segoe UI", "Microsoft YaHei", "PingFang SC", "Hiragino Sans GB", sans-serif',
  },
  components: {
    Layout: {
      siderBg: "#0B1F1A",
      headerBg: "#FFFFFF",
      bodyBg: "#F5F7F6",
    },
    Menu: {
      darkItemBg: "#0B1F1A",
      darkItemSelectedBg: "#0F6B5C",
      darkItemColor: "rgba(255,255,255,0.72)",
      darkItemSelectedColor: "#FFFFFF",
    },
  },
};
