//! What a kernel can use: `use ichor::*;`. Lengths are in meters. x is east, y is up and z is south.
//!
//! `ichor help kernels` lists the public functions of this file with their comments, up to the line of the glue.
use std::iter::Sum;
use std::ops::{Add, AddAssign, Div, DivAssign, Mul, MulAssign, Neg, Sub, SubAssign};

/// A point or a direction, with the fields x, y and z. + - * / take another one, part by part, or a number.
#[repr(C)]
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Vec3 {
    pub x: f32,
    pub y: f32,
    pub z: f32,
}

pub const fn vec3(x: f32, y: f32, z: f32) -> Vec3 {
    Vec3 { x, y, z }
}

impl Vec3 {
    pub const ZERO: Vec3 = vec3(0.0, 0.0, 0.0);
    pub const UP: Vec3 = vec3(0.0, 1.0, 0.0);
    #[inline]
    pub fn dot(self, to: Vec3) -> f32 {
        self.x * to.x + self.y * to.y + self.z * to.z
    }
    #[inline]
    pub fn cross(self, to: Vec3) -> Vec3 {
        vec3(self.y * to.z - self.z * to.y, self.z * to.x - self.x * to.z, self.x * to.y - self.y * to.x)
    }
    #[inline]
    pub fn length(self) -> f32 {
        self.dot(self).sqrt()
    }
    /// The square of the length, which costs less.
    #[inline]
    pub fn length_squared(self) -> f32 {
        self.dot(self)
    }
    #[inline]
    pub fn distance(self, to: Vec3) -> f32 {
        (to - self).length()
    }
    /// The same direction with the length 1, or zero for zero.
    #[inline]
    pub fn unit(self) -> Vec3 {
        let n = self.length();
        if n > 1e-9 { self / n } else { Vec3::ZERO }
    }
    /// A point on the way to `to`: 0 is here and 1 is there.
    #[inline]
    pub fn mix(self, to: Vec3, share: f32) -> Vec3 {
        self + (to - self) * share
    }
    /// The same direction, with `most` as its greatest length.
    #[inline]
    pub fn at_most(self, most: f32) -> Vec3 {
        let n = self.length();
        if n > most { self * (most / n) } else { self }
    }
    #[inline]
    pub fn min(self, o: Vec3) -> Vec3 {
        vec3(self.x.min(o.x), self.y.min(o.y), self.z.min(o.z))
    }
    #[inline]
    pub fn max(self, o: Vec3) -> Vec3 {
        vec3(self.x.max(o.x), self.y.max(o.y), self.z.max(o.z))
    }
}

macro_rules! by_parts {
    ($($op:ident $f:ident $assign:ident $g:ident)*) => { $(
        impl $op for Vec3 {
            type Output = Vec3;
            #[inline]
            fn $f(self, o: Vec3) -> Vec3 {
                vec3(self.x.$f(o.x), self.y.$f(o.y), self.z.$f(o.z))
            }
        }
        impl $op<f32> for Vec3 {
            type Output = Vec3;
            #[inline]
            fn $f(self, k: f32) -> Vec3 {
                vec3(self.x.$f(k), self.y.$f(k), self.z.$f(k))
            }
        }
        impl $assign for Vec3 {
            #[inline]
            fn $g(&mut self, o: Vec3) {
                *self = (*self).$f(o);
            }
        }
        impl $assign<f32> for Vec3 {
            #[inline]
            fn $g(&mut self, k: f32) {
                *self = (*self).$f(k);
            }
        }
    )* };
}
by_parts!(Add add AddAssign add_assign  Sub sub SubAssign sub_assign  Mul mul MulAssign mul_assign  Div div DivAssign div_assign);

impl Mul<Vec3> for f32 {
    type Output = Vec3;
    #[inline]
    fn mul(self, v: Vec3) -> Vec3 {
        v * self
    }
}
impl Neg for Vec3 {
    type Output = Vec3;
    #[inline]
    fn neg(self) -> Vec3 {
        vec3(-self.x, -self.y, -self.z)
    }
}
impl Sum for Vec3 {
    fn sum<I: Iterator<Item = Vec3>>(all: I) -> Vec3 {
        all.fold(Vec3::ZERO, Add::add)
    }
}

/// How something is turned. `a * b` turns by `b` and then by `a`, and `a * v` turns the point `v`.
#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Quat {
    pub x: f32,
    pub y: f32,
    pub z: f32,
    pub w: f32,
}

impl Quat {
    /// Not turned: the front looks north, to -z.
    pub const NONE: Quat = Quat { x: 0.0, y: 0.0, z: 0.0, w: 1.0 };
    /// Turned around an axis of the length 1, in radians.
    #[inline]
    pub fn around(axis: Vec3, radians: f32) -> Quat {
        let (s, w) = (radians * 0.5).sin_cos();
        Quat { x: axis.x * s, y: axis.y * s, z: axis.z * s, w }
    }
    /// Turned so that the front looks along `way`, and the top as far up as it can.
    #[inline]
    pub fn facing(way: Vec3) -> Quat {
        let flat = (way.x * way.x + way.z * way.z).sqrt();
        Quat::around(Vec3::UP, (-way.x).atan2(-way.z)) * Quat::around(vec3(1.0, 0.0, 0.0), way.y.atan2(flat))
    }
}
impl Default for Quat {
    fn default() -> Quat {
        Quat::NONE
    }
}
impl Mul for Quat {
    type Output = Quat;
    #[inline]
    fn mul(self, b: Quat) -> Quat {
        Quat {
            x: self.w * b.x + self.x * b.w + self.y * b.z - self.z * b.y,
            y: self.w * b.y - self.x * b.z + self.y * b.w + self.z * b.x,
            z: self.w * b.z + self.x * b.y - self.y * b.x + self.z * b.w,
            w: self.w * b.w - self.x * b.x - self.y * b.y - self.z * b.z,
        }
    }
}
impl Mul<Vec3> for Quat {
    type Output = Vec3;
    #[inline]
    fn mul(self, v: Vec3) -> Vec3 {
        let q = vec3(self.x, self.y, self.z);
        let t = q.cross(v) * 2.0;
        v + t * self.w + q.cross(t)
    }
}

/// Random numbers. The engine fills in an argument of this type from the world's own, so a test gives the same result each
/// time. Keep it in the state to go on with it.
#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Rng {
    state: u64,
}

impl Rng {
    pub const fn new(seed: u64) -> Rng {
        Rng { state: seed }
    }
    /// 64 random bits.
    #[inline]
    pub fn bits(&mut self) -> u64 {
        self.state = self.state.wrapping_add(0x9e37_79b9_7f4a_7c15);
        let mut a = self.state;
        a = (a ^ (a >> 32)).wrapping_mul(0xd6e8_feb8_6659_fd93);
        a = (a ^ (a >> 32)).wrapping_mul(0xd6e8_feb8_6659_fd93);
        a ^ (a >> 32)
    }
    /// From 0 up to 1.
    #[inline]
    pub fn unit(&mut self) -> f32 {
        (self.bits() >> 40) as f32 * (1.0 / 16_777_216.0)
    }
    #[inline]
    pub fn range(&mut self, low: f32, high: f32) -> f32 {
        low + (high - low) * self.unit()
    }
    /// A whole number from 0 up to `end`, without it.
    #[inline]
    pub fn below(&mut self, end: u32) -> u32 {
        (((self.bits() >> 32) * u64::from(end)) >> 32) as u32
    }
    /// A point in a ball around zero with the radius 1.
    #[inline]
    pub fn in_ball(&mut self) -> Vec3 {
        const STEP: f32 = 1.0 / 1_048_576.0;
        const PART: u64 = 0x1f_ffff;
        loop {
            let a = self.bits();
            let part = |bits: u64| (bits & PART) as i32 as f32 * STEP - 1.0;
            let v = vec3(part(a), part(a >> 21), part(a >> 42));
            if v.dot(v) <= 1.0 {
                return v;
            }
        }
    }
    /// A direction with the length 1.
    #[inline]
    pub fn direction(&mut self) -> Vec3 {
        loop {
            let v = self.in_ball();
            if v.length_squared() > 1e-4 {
                return v.unit();
            }
        }
    }
}

/// Copies of a model for `self.show(copies, { model: "moth" })` in a rule. Places are those of the world.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Copies {
    at: Vec<Vec3>,
    turn: Vec<Quat>,
    size: Vec<f32>,
}

impl Copies {
    /// One copy at each place, not turned, in the size that the model has.
    pub fn at(places: &[Vec3]) -> Copies {
        Copies { at: places.to_vec(), turn: Vec::new(), size: Vec::new() }
    }
    /// The turn of each copy, as many as there are places.
    #[track_caller]
    pub fn turned(mut self, turns: &[Quat]) -> Copies {
        assert!(turns.len() == self.at.len(), "there are {} turns for {} copies", turns.len(), self.at.len());
        self.turn = turns.to_vec();
        self
    }
    /// How large each copy is: 1 is the size of the model.
    #[track_caller]
    pub fn sized(mut self, sizes: &[f32]) -> Copies {
        assert!(sizes.len() == self.at.len(), "there are {} sizes for {} copies", sizes.len(), self.at.len());
        self.size = sizes.to_vec();
        self
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// The glue: what the engine's own code around a kernel uses. It writes that code from the signatures of the kernels.

#[doc(hidden)]
pub mod glue {
    use super::{Copies, Quat, Rng, Vec3};
    use std::alloc::{GlobalAlloc, Layout};
    use std::cell::Cell;
    use std::collections::{BTreeMap, HashMap, VecDeque};
    use std::hash::Hash;

    #[link(wasm_import_module = "ichor")]
    unsafe extern "C" {
        fn panicked(why: *const u8, why_length: usize, file: *const u8, file_length: usize, line: u32);
    }

    fn stop(why: &str, file: &str, line: u32) {
        unsafe { panicked(why.as_ptr(), why.len(), file.as_ptr(), file.len(), line) }
    }

    /// Memory for one call. Each piece has a size that is a power of two, and pieces that were given back are used again for
    /// the same size. The engine puts these variables back before each call.
    struct Heap {
        next: Cell<usize>,
        free: [Cell<usize>; 32],
    }
    unsafe impl Sync for Heap {}
    #[global_allocator]
    static HEAP: Heap = Heap { next: Cell::new(0), free: [const { Cell::new(0) }; 32] };

    unsafe extern "C" {
        static __heap_base: u8;
    }

    fn class_of(size: usize) -> usize {
        size.max(16).next_power_of_two().trailing_zeros() as usize
    }

    impl Heap {
        fn grow(&self, from: usize, size: usize) -> usize {
            let end = std::arch::wasm32::memory_size(0) << 16;
            if size > end || from > end - size {
                stop("the kernel needs more than the 64 MB of memory that a call has", "", 0);
                std::arch::wasm32::unreachable();
            }
            self.next.set(from + size);
            from
        }
    }

    unsafe impl GlobalAlloc for Heap {
        unsafe fn alloc(&self, l: Layout) -> *mut u8 {
            let class = class_of(l.size().max(l.align()));
            if class >= self.free.len() {
                self.grow(usize::MAX, usize::MAX);
            }
            let again = self.free[class].get();
            if again != 0 {
                self.free[class].set(unsafe { *(again as *const usize) });
                return again as *mut u8;
            }
            let next = if self.next.get() == 0 { &raw const __heap_base as usize } else { self.next.get() };
            self.grow(next.next_multiple_of(l.align().max(16)), 1 << class) as *mut u8
        }
        unsafe fn alloc_zeroed(&self, l: Layout) -> *mut u8 {
            let at = unsafe { self.alloc(l) };
            unsafe { at.write_bytes(0, l.size()) };
            at
        }
        unsafe fn dealloc(&self, at: *mut u8, l: Layout) {
            let class = class_of(l.size().max(l.align()));
            unsafe { *(at as *mut usize) = self.free[class].get() };
            self.free[class].set(at as usize);
        }
        unsafe fn realloc(&self, at: *mut u8, l: Layout, size: usize) -> *mut u8 {
            let was = class_of(l.size().max(l.align()));
            let class = class_of(size.max(l.align()));
            if class <= was {
                return at;
            }
            // The last piece grows where it is.
            if at as usize + (1 << was) == self.next.get() && class < self.free.len() {
                self.grow(at as usize, 1 << class);
                return at;
            }
            let to = unsafe { self.alloc(Layout::from_size_align_unchecked(size, l.align())) };
            unsafe { to.copy_from_nonoverlapping(at, l.size()) };
            unsafe { self.dealloc(at, l) };
            to
        }
    }

    /// Room for what a call takes.
    pub fn room(length: u32) -> u32 {
        Vec::<u8>::with_capacity(length as usize).leak().as_ptr() as u32
    }

    /// Runs a kernel on the bytes at a place. Returns where its own are, and in the lower half how many.
    pub fn call(at: u32, length: u32, kernel: fn(&mut In, &mut Out)) -> u64 {
        std::panic::set_hook(Box::new(|p| {
            let why = p.payload().downcast_ref::<&str>().copied().or(p.payload().downcast_ref::<String>().map(String::as_str));
            let (file, line) = p.location().map_or(("", 0), |l| (l.file(), l.line()));
            stop(why.unwrap_or("the kernel stopped"), file, line);
        }));
        let mut from = In { left: unsafe { std::slice::from_raw_parts(at as *const u8, length as usize) } };
        let mut to = Out { bytes: Vec::new() };
        kernel(&mut from, &mut to);
        let made = to.bytes.leak();
        (made.as_ptr() as u64) << 32 | made.len() as u64
    }

    pub struct In {
        left: &'static [u8],
    }
    pub struct Out {
        bytes: Vec<u8>,
    }
    impl In {
        fn bytes(&mut self, n: usize) -> &'static [u8] {
            let (a, b) = self.left.split_at(n);
            self.left = b;
            a
        }
        pub fn take<T: Data>(&mut self) -> T {
            T::take(self)
        }
        pub fn state<T: Data>(&mut self) -> T {
            u32::take(self);
            T::take(self)
        }
    }
    impl Out {
        pub fn put<T: Data>(&mut self, x: &T) {
            x.put(self);
        }
        /// A state, with its length before it.
        pub fn state<T: Data>(&mut self, x: &T) {
            let at = self.bytes.len();
            0u32.put(self);
            x.put(self);
            let n = (self.bytes.len() - at - 4) as u32;
            self.bytes[at..at + 4].copy_from_slice(&n.to_le_bytes());
        }
    }

    /// What goes in and out of a kernel, as bytes.
    pub trait Data: Sized {
        /// Whether the bytes are those that it has in memory, so that many can be copied at once.
        const FLAT: bool = false;
        fn put(&self, to: &mut Out);
        fn take(from: &mut In) -> Self;
    }

    macro_rules! numbers {
        ($($t:ty)*) => { $(
            impl Data for $t {
                const FLAT: bool = true;
                #[inline]
                fn put(&self, to: &mut Out) {
                    to.bytes.extend_from_slice(&self.to_le_bytes());
                }
                #[inline]
                fn take(from: &mut In) -> $t {
                    let mut b = [0; size_of::<$t>()];
                    b.copy_from_slice(from.bytes(size_of::<$t>()));
                    <$t>::from_le_bytes(b)
                }
            }
        )* };
    }
    numbers!(u8 i8 u16 i16 u32 i32 u64 i64 usize isize f32 f64);

    /// A struct whose fields go one after the other.
    #[macro_export]
    #[doc(hidden)]
    macro_rules! ichor_struct {
        ($t:ty { $($f:tt: $of:ty),* $(,)? }) => {
            impl $crate::glue::Data for $t {
                const FLAT: bool = true $(&& <$of as $crate::glue::Data>::FLAT)* && ::core::mem::size_of::<$t>() == 0 $(+ ::core::mem::size_of::<$of>())*;
                #[inline]
                fn put(&self, to: &mut $crate::glue::Out) {
                    $(<$of as $crate::glue::Data>::put(&self.$f, to);)*
                    let _ = to;
                }
                #[inline]
                fn take(from: &mut $crate::glue::In) -> Self {
                    let _ = &from;
                    Self { $($f: <$of as $crate::glue::Data>::take(from)),* }
                }
            }
        };
    }
    /// An enum whose names hold nothing. The last name stands for all numbers that are left.
    #[macro_export]
    #[doc(hidden)]
    macro_rules! ichor_names {
        ($t:ident { $($name:ident = $n:literal),* } $last:ident) => {
            impl $crate::glue::Data for $t {
                fn put(&self, to: &mut $crate::glue::Out) {
                    let n: u32 = match self { $(Self::$name => $n),* };
                    $crate::glue::Data::put(&n, to);
                }
                fn take(from: &mut $crate::glue::In) -> Self {
                    match <u32 as $crate::glue::Data>::take(from) { $($n => Self::$name,)* _ => Self::$last }
                }
            }
        };
    }
    ichor_struct!(Vec3 { x: f32, y: f32, z: f32 });
    ichor_struct!(Quat { x: f32, y: f32, z: f32, w: f32 });
    ichor_struct!(Rng { state: u64 });

    impl Data for () {
        fn put(&self, _: &mut Out) {}
        fn take(_: &mut In) {}
    }
    impl Data for bool {
        fn put(&self, to: &mut Out) {
            u8::from(*self).put(to);
        }
        fn take(from: &mut In) -> bool {
            u8::take(from) != 0
        }
    }
    impl Data for String {
        fn put(&self, to: &mut Out) {
            (self.len() as u32).put(to);
            to.bytes.extend_from_slice(self.as_bytes());
        }
        fn take(from: &mut In) -> String {
            let n = u32::take(from) as usize;
            String::from_utf8_lossy(from.bytes(n)).into_owned()
        }
    }
    fn put_list<T: Data>(all: &[T], to: &mut Out) {
        (all.len() as u32).put(to);
        if T::FLAT {
            to.bytes.extend_from_slice(unsafe { std::slice::from_raw_parts(all.as_ptr().cast(), size_of_val(all)) });
        } else {
            for x in all {
                x.put(to);
            }
        }
    }
    impl<T: Data> Data for Vec<T> {
        fn put(&self, to: &mut Out) {
            put_list(self, to);
        }
        fn take(from: &mut In) -> Vec<T> {
            let n = u32::take(from) as usize;
            if !T::FLAT {
                return (0..n).map(|_| T::take(from)).collect();
            }
            let bytes = from.bytes(n * size_of::<T>());
            let mut out = Vec::<T>::with_capacity(n);
            unsafe {
                out.as_mut_ptr().cast::<u8>().copy_from_nonoverlapping(bytes.as_ptr(), bytes.len());
                out.set_len(n);
            }
            out
        }
    }
    impl<T: Data> Data for Option<T> {
        fn put(&self, to: &mut Out) {
            self.is_some().put(to);
            if let Some(x) = self {
                x.put(to);
            }
        }
        fn take(from: &mut In) -> Option<T> {
            bool::take(from).then(|| T::take(from))
        }
    }
    impl<T: Data, const N: usize> Data for [T; N] {
        const FLAT: bool = T::FLAT;
        fn put(&self, to: &mut Out) {
            for x in self {
                x.put(to);
            }
        }
        fn take(from: &mut In) -> [T; N] {
            std::array::from_fn(|_| T::take(from))
        }
    }
    macro_rules! tuples {
        ($(($($t:ident $n:tt),*))*) => { $(
            impl<$($t: Data),*> Data for ($($t,)*) {
                fn put(&self, to: &mut Out) {
                    $(self.$n.put(to);)*
                }
                fn take(from: &mut In) -> Self {
                    ($($t::take(from),)*)
                }
            }
        )* };
    }
    tuples!((A 0) (A 0, B 1) (A 0, B 1, C 2) (A 0, B 1, C 2, D 3));

    impl<T: Data> Data for VecDeque<T> {
        fn put(&self, to: &mut Out) {
            (self.len() as u32).put(to);
            for x in self {
                x.put(to);
            }
        }
        fn take(from: &mut In) -> VecDeque<T> {
            Vec::take(from).into()
        }
    }
    impl<K: Data + Ord, V: Data> Data for BTreeMap<K, V> {
        fn put(&self, to: &mut Out) {
            (self.len() as u32).put(to);
            for (k, v) in self {
                k.put(to);
                v.put(to);
            }
        }
        fn take(from: &mut In) -> BTreeMap<K, V> {
            (0..u32::take(from)).map(|_| (K::take(from), V::take(from))).collect()
        }
    }
    impl<K: Data + Ord + Hash, V: Data> Data for HashMap<K, V> {
        fn put(&self, to: &mut Out) {
            let mut all: Vec<(&K, &V)> = self.iter().collect();
            all.sort_by(|a, b| a.0.cmp(b.0));
            (all.len() as u32).put(to);
            for (k, v) in all {
                k.put(to);
                v.put(to);
            }
        }
        fn take(from: &mut In) -> HashMap<K, V> {
            (0..u32::take(from)).map(|_| (K::take(from), V::take(from))).collect()
        }
    }
    impl Data for Copies {
        fn put(&self, to: &mut Out) {
            self.at.put(to);
            self.turn.put(to);
            self.size.put(to);
        }
        fn take(from: &mut In) -> Copies {
            Copies { at: Vec::take(from), turn: Vec::take(from), size: Vec::take(from) }
        }
    }
}
