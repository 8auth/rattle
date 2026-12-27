use crate::executor::polls;
use crate::{block_on, sleep, spawn, yield_now, JoinError};
use std::cell::{Cell, RefCell};
use std::future::Future;
use std::pin::Pin;
use std::rc::Rc;
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, OnceLock};
use std::task::{Context, Poll, Waker};
use std::time::{Duration, Instant};

/// Sets its flag when dropped.
struct Dropped(Rc<Cell<bool>>);

impl Drop for Dropped {
    fn drop(&mut self) {
        self.0.set(true);
    }
}

#[test]
fn spawned_tasks_run_beside_the_main_future_and_give_their_output() {
    let order = Rc::new(RefCell::new(Vec::new()));
    let log = Rc::clone(&order);
    let outputs = block_on(async move {
        let first = Rc::clone(&log);
        let a = spawn(async move {
            first.borrow_mut().push("a starts");
            yield_now().await;
            first.borrow_mut().push("a ends");
            1
        });
        let second = Rc::clone(&log);
        let b = spawn(async move {
            second.borrow_mut().push("b runs");
            "two"
        });
        (a.await, b.await)
    });
    assert_eq!(outputs, (Ok(1), Ok("two")));
    // a yields, so b runs between its two halves.
    assert_eq!(*order.borrow(), ["a starts", "b runs", "a ends"]);
}

#[test]
fn a_panic_fails_only_its_task() {
    let (bad, good) = block_on(async {
        let bad = spawn(async {
            yield_now().await;
            panic!("boom");
        });
        let good = spawn(async {
            yield_now().await;
            yield_now().await;
            7
        });
        (bad.await, good.await)
    });
    assert_eq!(bad, Err::<(), _>(JoinError::Panicked("boom".into())));
    assert_eq!(good, Ok(7));
}

#[test]
fn abort_drops_the_task_where_it_waits() {
    let dropped = Rc::new(Cell::new(false));
    let flag = Rc::clone(&dropped);
    let result = block_on(async move {
        let task = spawn(async move {
            let _guard = Dropped(flag);
            sleep(Duration::from_secs(3600)).await;
            "never"
        });
        yield_now().await;
        assert!(!task.is_finished());
        task.abort();
        task.await
    });
    assert_eq!(result, Err(JoinError::Cancelled));
    assert!(dropped.get());
}

#[test]
fn tasks_left_running_are_cancelled_when_block_on_returns() {
    let dropped = Rc::new(Cell::new(false));
    let flag = Rc::clone(&dropped);
    let handle = block_on(async move {
        let handle = spawn(async move {
            let _guard = Dropped(flag);
            std::future::pending::<()>().await;
        });
        yield_now().await;
        handle
    });
    assert!(dropped.get());
    assert!(handle.is_finished());
    // The thread is free for the next runtime.
    assert_eq!(block_on(async { 5 }), 5);
}

/// Pending until its flag is set, then ready; keeps the last waker.
struct Gate {
    open: Arc<Mutex<(bool, Option<Waker>)>>,
}

impl Future for Gate {
    type Output = ();
    fn poll(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<()> {
        let mut state = self.open.lock().unwrap();
        if state.0 {
            return Poll::Ready(());
        }
        state.1 = Some(cx.waker().clone());
        Poll::Pending
    }
}

#[test]
fn a_wake_from_another_thread_ends_the_wait() {
    let open = Arc::new(Mutex::new((false, None::<Waker>)));
    let theirs = Arc::clone(&open);
    let opener = std::thread::spawn(move || {
        std::thread::sleep(Duration::from_millis(50));
        let waker = {
            let mut state = theirs.lock().unwrap();
            state.0 = true;
            state.1.take()
        };
        waker.expect("the gate was polled first").wake();
    });
    let start = Instant::now();
    // Nothing else is due for 5 s: only the wake can end the wait sooner.
    let result = block_on(crate::timeout(Duration::from_secs(5), Gate { open }));
    assert_eq!(result, Ok(()));
    assert!(start.elapsed() < Duration::from_secs(4), "{:?}", start.elapsed());
    opener.join().unwrap();
}

/// On a cache line of its own, so that a write to one is not held up by the others.
#[derive(Default)]
#[repr(align(128))]
struct Alone<T>(T);

/// What a waking thread of the next test shares with its task.
#[derive(Default)]
struct Race {
    waker: OnceLock<Waker>,
    /// Written by the waking thread, before it wakes.
    written: Alone<AtomicU64>,
    /// The last number that the woken task read.
    read: Alone<AtomicU64>,
}

impl Race {
    /// Wakes the task, and again just as its poll begins, after writing `round`. Whether the task read it.
    /// `turns` counts how often the main future ran, once for each turn of the executor's loop.
    fn round(&self, waker: &Waker, round: u64, turns: &AtomicU64) -> bool {
        waker.wake_by_ref();
        for _ in 0..round * 7919 % 401 {
            std::hint::spin_loop();
        }
        self.written.0.store(round, Ordering::Release);
        waker.wake_by_ref();
        // Most rounds end here, without a look at `turns`, which would slow the executor down.
        for _ in 0..10_000 {
            if self.read.0.load(Ordering::Acquire) == round {
                return true;
            }
            std::hint::spin_loop();
        }
        // It is in the queue or about to be polled, so one more turn is enough.
        let from = turns.load(Ordering::Acquire);
        while turns.load(Ordering::Acquire) <= from + 1000 {
            std::thread::sleep(Duration::from_micros(50));
        }
        self.read.0.load(Ordering::Acquire) == round
    }
}

#[test]
fn a_wake_at_the_start_of_a_poll_is_not_lost() {
    // Several, because one of them may share a processor with the executor, and then its wakes never meet a poll.
    const WAKING: usize = 3;
    let turns = Arc::new(Alone(AtomicU64::new(0)));
    let ended = Arc::new(AtomicUsize::new(0));
    let lost = Arc::new(AtomicBool::new(false));
    let races: Vec<Arc<Race>> = (0..WAKING).map(|_| Arc::default()).collect();
    let waking: Vec<_> = races.iter().map(|race| {
        let (race, turns, ended, lost) = (Arc::clone(race), Arc::clone(&turns), Arc::clone(&ended), Arc::clone(&lost));
        std::thread::spawn(move || {
            let waker = loop {
                if let Some(waker) = race.waker.get() {
                    break waker;
                }
                std::thread::yield_now();
            };
            let start = Instant::now();
            // The time ends the test early on a slow machine, or on one with a single processor.
            for round in 1..=100_000 {
                if lost.load(Ordering::Relaxed) || start.elapsed() > Duration::from_secs(5) {
                    break;
                }
                if !race.round(waker, round, &turns.0) {
                    lost.store(true, Ordering::Relaxed);
                }
            }
            ended.fetch_add(1, Ordering::Release);
        })
    }).collect();
    block_on(async {
        for race in races {
            // It takes no lock and keeps its first waker: only the wake itself orders the two threads.
            spawn(std::future::poll_fn(move |cx| {
                let written = race.written.0.load(Ordering::Acquire);
                race.waker.get_or_init(|| cx.waker().clone());
                race.read.0.store(written, Ordering::Release);
                Poll::<()>::Pending
            }));
        }
        while ended.load(Ordering::Acquire) < WAKING {
            turns.0.fetch_add(1, Ordering::Release);
            yield_now().await;
        }
    });
    for thread in waking {
        thread.join().unwrap();
    }
    assert!(!lost.load(Ordering::Relaxed), "a task never saw what was written before it was woken");
}

#[test]
fn only_the_woken_task_is_polled() {
    block_on(async {
        // Ten tasks that wait forever, and one that ends and keeps its
        // waker; the next task takes its place in the table.
        for _ in 0..10 {
            spawn(std::future::pending::<()>());
        }
        let kept = Rc::new(RefCell::new(None::<Waker>));
        let keep = Rc::clone(&kept);
        let ended = spawn(std::future::poll_fn(move |cx| {
            *keep.borrow_mut() = Some(cx.waker().clone());
            Poll::Ready(())
        }));
        ended.await.unwrap();
        spawn(std::future::pending::<()>());
        yield_now().await;
        let before = polls();
        yield_now().await;
        assert_eq!(polls() - before, 1, "only the main future ran");
        // The old task's waker reaches no task, not the one in its slot.
        kept.borrow_mut().take().unwrap().wake();
        let before = polls();
        yield_now().await;
        assert_eq!(polls() - before, 1, "a stale waker polled a task");
    });
}

#[test]
#[should_panic(expected = "runtime: block_on inside block_on")]
fn block_on_inside_block_on_is_refused() {
    block_on(async { block_on(async {}) });
}
