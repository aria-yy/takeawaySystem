import type { ThemeSlug } from './astryx-themes'

export type ThemeOption = {
  slug: ThemeSlug
  label: string
  blurb: string
  /** Official sandbox / docs hint for reviewers */
  ref: string
}

/** Higher-chroma first; Stone kept as gray baseline contrast. */
export const THEME_OPTIONS: ThemeOption[] = [
  {
    slug: 'butter',
    label: 'Butter',
    blurb: '金黄油底 + 高饱和品牌蓝强调（Sarina / Outfit）',
    ref: 'https://astryx.atmeta.com/sandbox/pages/butter-palette/',
  },
  {
    slug: 'matcha',
    label: 'Matcha',
    blurb: '抹茶绿有机色板，餐饮感更强（DM Sans / Playwrite）',
    ref: 'https://astryx.atmeta.com/sandbox/themes/',
  },
  {
    slug: 'y2k',
    label: 'Y2K',
    blurb: '高饱和流行色 + 跳色强调（Poppins / Crimson Text）',
    ref: 'https://astryx.atmeta.com/sandbox/pages/y2k-palette/',
  },
  {
    slug: 'stone',
    label: 'Stone',
    blurb: '灰石板基线（对比用；你反馈偏灰）',
    ref: 'https://astryx.atmeta.com/sandbox/themes/',
  },
]

export const DEFAULT_COMPARE_THEME: ThemeSlug = 'butter'
