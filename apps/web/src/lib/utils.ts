import { createCn } from "cn/config";

/**
 * Class-name merger (clsx + tailwind-merge semantics) that knows Pulse's custom type
 * scale, so `text-body-md` is treated as a font size and doesn't knock out a text
 * color such as `text-on-surface` (or vice versa).
 */
export const cn = createCn({
  extend: {
    classGroups: {
      "font-size": [
        {
          text: [
            "display-lg",
            "display-lg-mobile",
            "headline-lg",
            "headline-md",
            "title-sm",
            "body-md",
            "body-sm",
            "label-lg",
            "label-sm",
            "mono-sm",
          ],
        },
      ],
    },
  },
});
