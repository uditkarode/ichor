//! Moths that circle a bulb and scatter from someone who comes near.
use ichor::*;

/// All moths of one lamp.
#[state]
pub struct Swarm {
    at: Vec<Vec3>,
    speed: Vec<Vec3>,
    rng: Rng,
}

pub struct Step {
    pub copies: Copies,
    /// How afraid they are: 0 for not at all, and 1.5 at the most.
    pub stirred: f32,
}

/// Moths in a ball around a point.
#[kernel]
pub fn new(count: u32, around: Vec3, mut rng: Rng) -> Swarm {
    let at = (0..count).map(|_| around + rng.in_ball() * 0.8).collect();
    Swarm { at, speed: vec![Vec3::ZERO; count as usize], rng }
}

/// Moves all of them on by `dt` seconds.
#[kernel]
pub fn step(swarm: &mut Swarm, dt: f32, bulb: Vec3, scare: Vec3) -> Step {
    let mut stirred = 0.0;
    for (at, speed) in swarm.at.iter_mut().zip(&mut swarm.speed) {
        let away = *at - scare;
        let fear = (1.5 - away.length()).max(0.0);
        let pull = (bulb - *at) * 2.0 + away * fear * 8.0 + swarm.rng.in_ball() * 3.0;
        *speed = (*speed + pull * dt) * 0.96;
        *at += *speed * dt;
        stirred += fear;
    }
    Step { copies: Copies::at(&swarm.at), stirred: stirred / swarm.at.len() as f32 }
}
