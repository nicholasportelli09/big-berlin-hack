// Umbrella module: the app writes `import SummitCore` and gets every backend module.
// The flow (router model -> specialist model -> tools) is decided by the models; there is no hand-written
// orchestrator here yet. See README.md.
@_exported import SummitContract
@_exported import SummitInference
@_exported import SummitPartners
@_exported import SummitTools
@_exported import SummitVision
@_exported import SummitVoice
