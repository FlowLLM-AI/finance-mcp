"""Drive the same job, identity and parameters as a timer, without waiting for a tick."""


async def tick(manager, name, phase="scheduled", due=None):
    timer = manager.app.schedules.timers[name]
    init = phase == "init"
    target = timer.config.init_job if init else timer.config.job
    job = manager.get_visible(target, timer.caller)
    assert job is not None
    return await manager.execute(job, {} if init else timer.config.params, timer.caller, phase, due=due)
