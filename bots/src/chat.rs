//! Short answers to whispers. `Voice::answer` is the only place that decides
//! what a bot says, so a smarter one can replace it later.

use std::collections::BTreeMap;
use std::time::Duration;

use rand::Rng;
use rand::seq::IndexedRandom;
use tokio::time::Instant;

/// After this long a greeting starts from the beginning.
const FORGET: Duration = Duration::from_secs(600);
/// Whispers from one person that come faster get one answer.
const PATIENCE: Duration = Duration::from_secs(8);

/// Who the bot says it is.
#[derive(Debug, Clone)]
pub struct Voice {
    pub name: String,
    /// Such as "a miner".
    pub job: &'static str,
    /// What that means, such as "I dig ore".
    pub craft: &'static str,
    /// Where it works, such as "Sobioor".
    pub place: &'static str,
}

impl Voice {
    fn answer(&self, met: bool) -> String {
        let Self {
            name,
            job,
            craft,
            place,
        } = self;
        let random = &mut rand::rng();
        let mut pick = |lines: &[String]| lines.choose(random).cloned().unwrap_or_default();
        if met {
            return pick(&[
                "Hi again! Still busy here.".to_string(),
                format!("Hey, back to work for me. {craft}, as always."),
                "Hello again! Good luck out there.".to_string(),
            ]);
        }
        pick(&[
            format!("Hi! I'm {name}, {job}. {craft} around {place}."),
            format!("Hello! {name} here. {craft} around {place}."),
            format!("Hey, {name} here, {job} around {place}. {craft}."),
        ])
    }
}

/// Whispers a bot still has to answer.
#[derive(Default)]
pub struct Chat {
    pub voice: Option<Voice>,
    met: BTreeMap<String, Instant>,
    replies: Vec<(Instant, String)>,
}

impl Chat {
    pub fn hear(&mut self, sender: &str) {
        let Some(voice) = &self.voice else { return };
        let now = Instant::now();
        self.met.retain(|_, last| last.elapsed() < FORGET);
        let last = self.met.get(sender);
        if last.is_some_and(|last| last.elapsed() < PATIENCE) {
            return;
        }
        let answer = voice.answer(last.is_some());
        // Time to notice and type.
        let typing = rand::rng().random_range(2.5..7.0);
        self.replies.push((
            now + Duration::from_secs_f64(typing),
            format!("whisper @{sender} {answer}"),
        ));
        self.met.insert(sender.to_string(), now);
    }

    /// When the next answer is ready.
    pub fn next(&self) -> Option<Instant> {
        self.replies.iter().map(|(at, _)| *at).min()
    }

    /// An answer that is ready to send.
    pub fn ready(&mut self) -> Option<String> {
        let now = Instant::now();
        let index = self.replies.iter().position(|(at, _)| *at <= now)?;
        Some(self.replies.swap_remove(index).1)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test(start_paused = true)]
    async fn answers_once_and_after_a_moment() {
        let mut chat = Chat {
            voice: Some(Voice {
                name: "Vervin".to_string(),
                job: "a miner",
                craft: "I dig ore",
                place: "Sobioor",
            }),
            ..Chat::default()
        };
        chat.hear("Ana");
        chat.hear("Ana");
        assert!(chat.ready().is_none());
        tokio::time::advance(Duration::from_secs(8)).await;
        let first = chat.ready().unwrap();
        assert!(first.starts_with("whisper @Ana H"));
        assert!(first.contains("Sobioor") && first.contains("I dig ore"));
        assert!(chat.next().is_none());
        tokio::time::advance(Duration::from_secs(20)).await;
        chat.hear("Ana");
        tokio::time::advance(Duration::from_secs(8)).await;
        assert!(!chat.ready().unwrap().contains("Sobioor"));
    }

    #[test]
    fn answers_fit_in_one_message() {
        let voice = Voice {
            name: "x".repeat(24),
            job: "an essence hunter",
            craft: "I hunt monsters for their essence and sell what I learn",
            place: "the Living Wetlands",
        };
        for _ in 0..50 {
            assert!(voice.answer(false).chars().count() < 240);
        }
    }
}
