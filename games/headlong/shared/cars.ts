export const CAR = {
  sedan: {
    hw: 0.93,
    hl: 2.35,
    h: 1.45,
    w: [-1.42, 1.42, 0.335],
  },
  sport: {
    hw: 0.97,
    hl: 2.2,
    h: 1.22,
    w: [-1.32, 1.34, 0.35],
  },
  suv: {
    hw: 0.99,
    hl: 2.4,
    h: 1.78,
    w: [-1.45, 1.45, 0.39],
  },
  van: {
    hw: 1.03,
    hl: 2.75,
    h: 2.45,
    w: [-1.75, 1.6, 0.36],
  },
  bus: {
    hw: 1.27,
    hl: 5.8,
    h: 3.1,
    w: [-3.7, 3.1, 0.48],
  },
  taxi: {
    hw: 0.93,
    hl: 2.35,
    h: 1.45,
    w: [-1.42, 1.42, 0.335],
  },
} as const
export type Kind = keyof typeof CAR
export const fleet = Object.keys(CAR) as Kind[]
