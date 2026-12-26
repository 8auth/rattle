//! Sparklines: a small line without axes, for a number in a table that
//! shows how it got there. The scale goes from about the lowest number to
//! the highest, not from zero, as in a line chart.

use crate::draw::{line, mark, num, series, words_at, Plot};
use crate::scale::Scale;
use crate::{Chart, Words};
use ui::element::{BuildError, Element};

impl Chart {
    /// The chart as a sparkline: a line with a mark at each number, and no
    /// axes or legend. A missing value leaves a gap.
    pub fn sparkline(&self, words: &Words) -> Result<Element, BuildError> {
        let plot = Plot::new(self, Scale::of(self.numbers(), false));
        let mut drawing = Vec::new();
        if self.numbers().next().is_none() {
            drawing.push(words_at("missing", self.width as f64 / 2.0, self.height as f64 / 2.0, "middle", words.missing)?);
        } else {
            // The label says the first, last, lowest and highest number.
            let mut first = None;
            let mut last = None;
            let mut lowest = f64::INFINITY;
            let mut highest = f64::NEG_INFINITY;
            for value in self.numbers() {
                if first.is_none() {
                    first = Some(value);
                }
                last = Some(value);
                lowest = lowest.min(value);
                highest = highest.max(value);
            }
            if let (Some(first), Some(last)) = (first, last) {
                let text = [
                    (words.number)(first),
                    (words.number)(last),
                    (words.number)(lowest),
                    (words.number)(highest),
                ]
                .join(" ");
                drawing.push(words_at("label", self.width as f64 / 2.0, self.height as f64 - 4.0, "middle", &text)?);
            }
        }
        for (at, data) in self.series.iter().enumerate() {
            let mut path = String::new();
            let mut marks = Vec::new();
            let mut joined = false;
            for (place, value) in data.values.iter().enumerate() {
                if let Some(value) = value {
                    let (x, y) = (plot.x(place), plot.y(*value));
                    path += &format!("{}{} {}", if joined { "L" } else { "M" }, num(x), num(y));
                    marks.push(mark(at, x, y)?);
                }
                joined = value.is_some();
            }
            marks.insert(0, line(&path, at)?);
            drawing.push(series(at, marks)?);
        }
        self.figure("sparkline", drawing, Vec::new(), self.table(words)?)
    }
}
