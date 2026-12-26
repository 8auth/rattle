//! Sparklines: a small line without axes, for a number in a table that
//! shows how it got there. The scale goes from about the lowest number to
//! the highest, not from zero, as in a line chart.

use crate::draw::{line, mark, num, series, words_at, Plot};
use crate::scale::Scale;
use crate::{Chart, Words};
use ui::element::{BuildError, Element};

impl Chart {
    /// The chart as a sparkline: a line with a mark at each number, and no
    /// axes or legend. A missing value leaves a gap. Only the first series is
    /// drawn, like a pie.
    pub fn sparkline(&self, words: &Words) -> Result<Element, BuildError> {
        let data = self.series.first();
        let values = data.map_or(&[][..], |series| series.values.as_slice());
        let known: Vec<f64> = values.iter().flatten().copied().collect();
        let plot = Plot::tight(self, Scale::of(known.iter().copied(), false));
        let mut drawing = Vec::new();
        if known.is_empty() {
            drawing.push(words_at("missing", self.width as f64 / 2.0, self.height as f64 / 2.0, "middle", words.missing)?);
        } else {
            // The label says the first, last, lowest and highest number.
            let (first, last) = (known[0], *known.last().unwrap());
            let (lowest, highest) = known.iter().fold((f64::INFINITY, f64::NEG_INFINITY), |(low, high), value| {
                (low.min(*value), high.max(*value))
            });
            let text = [
                (words.number)(first),
                (words.number)(last),
                (words.number)(lowest),
                (words.number)(highest),
            ]
            .join(" ");
            drawing.push(words_at("label", self.width as f64 / 2.0, self.height as f64 - 4.0, "middle", &text)?);
        }
        if let Some(data) = data {
            let mut path = String::new();
            let mut marks = Vec::new();
            let mut joined = false;
            for (place, value) in data.values.iter().enumerate() {
                if let Some(value) = value {
                    let (x, y) = (plot.x(place), plot.y(*value));
                    path += &format!("{}{} {}", if joined { "L" } else { "M" }, num(x), num(y));
                    marks.push(mark(0, x, y)?);
                }
                joined = value.is_some();
            }
            marks.insert(0, line(&path, 0)?);
            drawing.push(series(0, marks)?);
        }
        self.figure("sparkline", drawing, Vec::new(), self.table(words)?)
    }
}
