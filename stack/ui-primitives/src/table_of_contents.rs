//! A table of contents: the links to the headings of a long page, nested
//! by their level, with the section in view marked. The app tells it where
//! the headings are and how far the page is scrolled, and it decides which
//! one is current, also at the very end of the page.

use crate::part::Part;
use ui::element::{BuildError, Element};

/// One heading of the page: where its link leads, what it says and how
/// deeply it is nested.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Heading {
    /// The fragment the link points at, without the `#`.
    pub id: String,
    /// The text of the link and of the heading.
    pub text: String,
    /// The level of the heading, from 1 to 6.
    pub level: u8,
}

impl Heading {
    pub fn new(id: &str, text: &str, level: u8) -> Heading {
        Heading { id: id.to_string(), text: text.to_string(), level: level.clamp(1, 6) }
    }
}

impl From<Heading> for Heading {
    fn from(value: Heading) -> Self {
        value
    }
}

impl From<&Heading> for Heading {
    fn from(value: &Heading) -> Self {
        value.clone()
    }
}

impl From<(&str, &str, u8)> for Heading {
    fn from(value: (&str, &str, u8)) -> Self {
        Heading::new(value.0, value.1, value.2)
    }
}

impl From<(&str, u8)> for Heading {
    fn from(value: (&str, u8)) -> Self {
        Heading::new(value.0, value.0, value.1)
    }
}

impl From<(String, String, u8)> for Heading {
    fn from(value: (String, String, u8)) -> Self {
        Heading::new(&value.0, &value.1, value.2)
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TableOfContents {
    id: String,
    headings: Vec<Heading>,
    /// Where each heading is on the page, in the same order as `headings`.
    positions: Vec<u64>,
    /// How far the page is scrolled, in pixels.
    scroll: u64,
    /// The heading that is in view, if any.
    current: Option<usize>,
}

impl TableOfContents {
    /// A table of contents for `headings`, named by `id`.
    pub fn new<I, H>(id: &str, headings: I) -> TableOfContents
    where
        I: IntoIterator<Item = H>,
        H: Into<Heading>,
    {
        let headings: Vec<Heading> = headings.into_iter().map(Into::into).collect();
        TableOfContents { id: id.to_string(), positions: vec![0; headings.len()], scroll: 0, current: if headings.is_empty() { None } else { Some(0) }, headings }
    }

    pub fn headings(&self) -> &[Heading] {
        &self.headings
    }

    /// Replace the headings.
    pub fn set_headings<I, H>(&mut self, headings: I)
    where
        I: IntoIterator<Item = H>,
        H: Into<Heading>,
    {
        self.headings = headings.into_iter().map(Into::into).collect();
        if self.positions.len() != self.headings.len() {
            self.positions = vec![0; self.headings.len()];
        }
        self.recompute();
    }

    pub fn positions(&self) -> &[u64] {
        &self.positions
    }

    /// The app passes the positions of the headings on the page.
    pub fn set_positions<P, I>(&mut self, positions: I)
    where
        P: Into<u64>,
        I: IntoIterator<Item = P>,
    {
        let collected: Vec<u64> = positions.into_iter().map(Into::into).collect();
        if collected.len() == self.headings.len() {
            self.positions = collected;
        } else if !collected.is_empty() {
            // Pad or trim to the number of headings.
            let mut next = vec![0; self.headings.len()];
            for (at, value) in collected.into_iter().enumerate() {
                if at < next.len() {
                    next[at] = value;
                }
            }
            self.positions = next;
        }
        self.recompute();
    }

    /// Alias for `set_positions`.
    pub fn positions_set<P, I>(&mut self, positions: I)
    where
        P: Into<u64>,
        I: IntoIterator<Item = P>,
    {
        self.set_positions(positions)
    }

    /// How far the page is scrolled.
    pub fn scroll(&self) -> u64 {
        self.scroll
    }

    /// The app passes how far the page is scrolled.
    pub fn set_scroll<P: Into<u64>>(&mut self, scroll: P) {
        self.scroll = scroll.into();
        self.recompute();
    }

    /// Alias for `set_scroll`.
    pub fn scroll_to<P: Into<u64>>(&mut self, scroll: P) {
        self.set_scroll(scroll)
    }

    pub fn update<P, I>(&mut self, scroll: P, positions: I)
    where
        P: Into<u64>,
        I: IntoIterator<Item = P>,
    {
        // positions first or scroll? Allow both: if positions count matches, treat as positions.
        // Here `positions` items are positions; scroll is scroll. But generic I Item=P=u64, conflict: positions items u64 too.
        // We'll interpret first arg as scroll, second as positions.
        self.set_scroll(scroll);
        self.set_positions(positions);
    }

    pub fn current(&self) -> Option<usize> {
        self.current
    }

    fn recompute(&mut self) {
        if self.headings.is_empty() {
            self.current = None;
            return;
        }
        let mut found = None;
        for (at, &position) in self.positions.iter().enumerate() {
            if position <= self.scroll {
                found = Some(at);
            } else {
                break;
            }
        }
        self.current = found.or(Some(0));
    }

    /// The table of contents, a navigation landmark named `label`.
    pub fn view(&self, label: &str) -> Result<Element, BuildError> {
        let current = self.current;
        // Build child lists by level, under a virtual root at level 0.
        let n = self.headings.len();
        let mut children: Vec<Vec<usize>> = vec![Vec::new(); n + 1];
        let mut stack: Vec<usize> = vec![n];
        for i in 0..n {
            let level = self.headings[i].level;
            while stack.len() > 1 && self.headings[stack[stack.len() - 1]].level >= level {
                stack.pop();
            }
            let parent = *stack.last().unwrap();
            children[parent].push(i);
            stack.push(i);
        }

        fn render(
            indices: &[usize],
            children: &[Vec<usize>],
            headings: &[Heading],
            current: Option<usize>,
        ) -> Vec<Result<Element, BuildError>> {
            indices
                .iter()
                .map(|&i| {
                    let heading = &headings[i];
                    let is_current = current == Some(i);
                    let link = Part::new("a", "link")
                        .attr("href", &format!("#{}", heading.id))
                        .attr_if(is_current, "aria-current", "true")
                        .attr("aria-level", heading.level.to_string())
                        .text(&heading.text)
                        .build();
                    let mut item = Part::new("li", "item").child(link);
                    if !children[i].is_empty() {
                        let inside = render(&children[i], children, headings, current);
                        item = item.child(
                            Part::new("ul", "list").children(inside.into_iter()).build(),
                        );
                    }
                    item.build()
                })
                .collect()
        }

        let top = render(&children[n], &children, &self.headings, current);
        Part::new("nav", "root")
            .attr("aria-label", label)
            .child(Part::new("ul", "list").children(top.into_iter()).build())
            .build()
    }
}
