using Unity.Core;
using Unity.Entities;

/// <summary>
/// S2: simulasyon sabit dt (S2Params.FixedDt = 1/60) ile ilerler; hem dogrulama
/// hem olcum modunda. SimulationSystemGroup'un BASINDA dunya zamani sabit
/// adimla degistirilir (PushTime), SONUNDA eski zamana donulur (PopTime).
/// Boylece S1 MovementSystem (SystemAPI.Time.DeltaTime okur) degismeden S2'de
/// sabit dt ile calisir. Kare suresi olcumu gercek zamanla (Time.unscaledDeltaTime,
/// S2DotsManager) yapilir; bu sistem onu etkilemez.
///
/// [DisableAutoCreation]: yalnizca S2DotsManager olusturur; S1 dunyasi degismez.
/// </summary>
[DisableAutoCreation]
[UpdateInGroup(typeof(SimulationSystemGroup), OrderFirst = true)]
public partial class S2FixedTimeSystem : SystemBase
{
    private double elapsed;

    protected override void OnUpdate()
    {
        elapsed += S2Params.FixedDt;
        World.PushTime(new TimeData(elapsed, S2Params.FixedDt));
    }
}

/// <summary>S2FixedTimeSystem'in kurdugu sabit zamani grup sonunda geri alir.</summary>
[DisableAutoCreation]
[UpdateInGroup(typeof(SimulationSystemGroup), OrderLast = true)]
public partial class S2RestoreTimeSystem : SystemBase
{
    protected override void OnUpdate()
    {
        World.PopTime();
    }
}
