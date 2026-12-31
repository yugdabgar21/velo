use std::hint::black_box;
use std::time::Instant;

#[link(name = "probe", kind = "raw-dylib")]
unsafe extern "C" {
    fn probe_packed(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn probe_basic(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn probe_chats(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn probe_hours(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn probe_directions(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn probe_emoji(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn probe_streaks(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn probe_with_emoji(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn probe_with_streaks(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn probe_combined(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
}

#[link(name = "rustbench", kind = "raw-dylib")]
unsafe extern "C" {
    fn rust_packed(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn rust_basic(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn rust_chats(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn rust_hours(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn rust_directions(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn rust_emoji(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn rust_streaks(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn rust_with_emoji(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn rust_with_streaks(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
    fn rust_combined(data: *const u8, len: usize, bins: *mut u32, size: usize) -> u64;
}

fn shuffle<T>(items: &mut [T], state: &mut u64) {
    for i in (1..items.len()).rev() {
        *state ^= *state << 13;
        *state ^= *state >> 7;
        *state ^= *state << 17;
        items.swap(i, *state as usize % (i + 1));
    }
}

fn main() {
    const N: usize = 5_000_000;
    const DAYS: usize = 5000;
    let mut data = Vec::with_capacity(N * 25);
    let mut expected = [0u32; 1058];
    let mut active = vec![[false; 256]; DAYS];
    let mut seed = 8675309u64;
    let mut random = || {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
        (seed >> 32) as usize
    };
    // Day-ordered records. Each 20-byte text contains zero to two emoji.
    for i in 0..N {
        let day = i / (N / DAYS) + 1;
        let chat = random() % 256;
        let hour = random() % 24;
        let sent = random() % 2;
        data.extend_from_slice(&[chat as u8, hour as u8, sent as u8]);
        data.extend_from_slice(&(day as u16).to_le_bytes());
        expected[chat] += 1;
        expected[256 + hour] += 1;
        expected[280 + sent] += 1;
        active[day - 1][chat] = true;
        let mut text = *b"hello     there     ";
        for start in [6, 16] {
            if random() % 3 == 0 {
                let kind = random() % 8;
                let emoji = char::from_u32(0x1f600 + kind as u32).unwrap();
                emoji.encode_utf8(&mut text[start..start + 4]);
                expected[282 + kind] += 1;
            }
        }
        data.extend_from_slice(&text);
    }
    // Independent reference from a daily calendar, without scanning messages.
    for chat in 0..256 {
        let mut run = 0u32;
        for (index, day) in active.iter().enumerate() {
            if day[chat] {
                run += 1;
                expected[290 + chat] = index as u32 + 1;
                expected[546 + chat] = run;
                expected[802 + chat] = expected[802 + chat].max(run);
            } else {
                run = 0;
            }
        }
    }
    drop(active);
    let packed: Vec<u8> = data.chunks_exact(25).flat_map(|row| row[..3].iter().copied()).collect();
    type Dll = unsafe extern "C" fn(*const u8, usize, *mut u32, usize) -> u64;
    let cases: &[(&str, Dll, Dll, &[u8], usize, usize, bool)] = &[
        ("packed", rust_packed, probe_packed, &packed, 0, 282, false),
        ("basic", rust_basic, probe_basic, &data, 0, 282, false),
        ("chats", rust_chats, probe_chats, &data, 0, 256, false),
        ("hours", rust_hours, probe_hours, &data, 256, 280, false),
        ("directions", rust_directions, probe_directions, &data, 280, 282, false),
        ("emoji", rust_emoji, probe_emoji, &data, 282, 290, false),
        ("streaks", rust_streaks, probe_streaks, &data, 290, 1058, false),
        ("with_emoji", rust_with_emoji, probe_with_emoji, &data, 0, 290, false),
        ("with_streaks", rust_with_streaks, probe_with_streaks, &data, 0, 1058, true),
        ("combined", rust_combined, probe_combined, &data, 0, 1058, false),
    ];
    let args: Vec<String> = std::env::args().collect();
    let runner: u64 = args[1].parse().unwrap();
    let mut order_seed = 0x5a17eed0_u64 + runner;
    let mut order: Vec<_> = (0..cases.len()).collect();
    shuffle(&mut order, &mut order_seed);
    let profile = args.get(2);
    if profile.is_none() {
        println!("runner,scenario,position,pair,first,rust_ns,blood_ns,records,verified");
    }
    for (position, index) in order.into_iter().enumerate() {
        let (name, rust, blood, input, start, end, skip_emoji) = cases[index];
        let mut reference = [0u32; 1058];
        reference[start..end].copy_from_slice(&expected[start..end]);
        if skip_emoji {
            reference[282..290].fill(0);
        }
        let measure = |engine: usize| {
            let mut counts = [0u32; 1058];
            let f = black_box([rust, blood][engine]);
            let records = black_box(input);
            let now = Instant::now();
            // Both exports use the same C ABI and element counts.
            let n = unsafe { f(records.as_ptr(), records.len(), counts.as_mut_ptr(), counts.len()) };
            let ns = now.elapsed().as_nanos();
            assert_eq!(n, N as u64);
            assert_eq!(counts, reference, "{name}, engine {engine}");
            ns
        };
        if let Some(engine) = profile {
            if name == "combined" {
                for _ in 0..30 {
                    measure(engine.parse().unwrap());
                }
            }
            continue;
        }
        for i in 0..6 {
            measure(i % 2);
            measure(1 - i % 2);
        }
        let mut first: Vec<usize> = (0..30).map(|i| i % 2).collect();
        shuffle(&mut first, &mut order_seed);
        for (trial, engine) in first.into_iter().enumerate() {
            let mut ns = [0; 2];
            ns[engine] = measure(engine);
            ns[1 - engine] = measure(1 - engine);
            let leader = ["rust", "blood"][engine];
            println!("{runner},{name},{position},{trial},{leader},{},{},{N},true", ns[0], ns[1]);
        }
    }
}
