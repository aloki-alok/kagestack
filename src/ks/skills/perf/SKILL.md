---
name: perf
description: Make something measurably faster, or explain why it is slow. Use for slow pages, slow queries, high latency, timeouts, or a speedup or regression claim.
---

# Perf

Read `${CLAUDE_PLUGIN_ROOT}/src/ks/principles.md` before step 1.

Every change ties to a measurement. Reading the code is not measuring it.

1. **Write the claim first,** in the words you would ship: "the campaign page loads in 2 s at p50 with 10k contacts".
2. **Measure the baseline** on the real path a user waits on, with realistic data. Run it at least 5 times.
   Done when you have the median, the range, and the error count.
3. **Find the limiter.** Profile in a run you do not report. List every request and query the path makes, with its calls, rows read and rows used, and every pass it makes over the data, with the copies it holds in memory. Mark the ones that ask the same question again, run once per row, read rows only to count or add them up, copy data only to read it again, or wait on an outside service before showing saved data.
   Name what bounds the number: a query, CPU, I/O, the network, a lock.
   Done when every call and pass on the list has a reason and you can answer "why not twice as fast?"
4. **Fix the cheapest way first,** and stop when the target is met:
   don't do the work, don't do it twice, do less, do it later, do it in the background, do it in parallel, do it cheaper.
   Change the design (the passes, the copies, how often you ask) before you add a cache or workers, or change the library or language. One pass that writes as it reads beats several full copies in memory.
   Race a small version of a new design against the best one you know before you polish it, and drop it if it loses. Before a rewrite in a faster language, race a small version of the same design in the old and new languages.
   When the download or install size is the problem, check the build settings and what the package ships before you rewrite code.
   Delete the code the fix replaces. When the fix removes calls, add a test that counts them, so they can't creep back.
5. **Measure again,** alternating old and new runs so warmup and caches favor neither. Use a quiet machine, because a busy one can move the same test by more than the gain.
   Done when the gap is bigger than the run-to-run spread.
6. **Check the number is real.**
   - Did anything error?
   - Is the answer the same? Compare the whole output of old and new on the same inputs, edge cases and each permission level included. Two errors match too, so check that both sides succeeded.
   - Was each side set up the way production runs it: the build, flags and settings that users get?
   - Does it hold on the worst input? Try the largest, the most nested and a damaged one. Time and memory grow no faster than the input, and a limit is checked before the memory is taken.
   - Does every process on the path stay inside production's memory limit? Fewer requests can mean one huge answer. Measure peak memory with several users at once, and run it again to see whether it keeps growing.
   - Is a public claim fair? Compare with the best rival, not only the slow one, and say where you lose.
   - Does the fix run more work at once? Compare the time for the whole batch with one at a time, count the failures, and check that the machine stays usable.
   - Does the gain fit the limits? Removing a step that takes 10% of the run gives at most about 11%.

## Reply

The verdict first (faster, slower, no difference, or inconclusive),
then before and after with the unit, the run count, the range, and the limiter.
