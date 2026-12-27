"""Drive a configured timer without waiting for the wall clock."""


async def tick(manager, name, phase="scheduled", due=None):
    timer = manager.app.schedules.timers[name]
    config = timer.config
    target = config.on_start if phase == "init" else config.job
    assert target
    job = manager.jobs[config.job if target is True else target]
    return await manager.execute(job, config.params, timer.caller, phase, due=due, schedule_name=name)
