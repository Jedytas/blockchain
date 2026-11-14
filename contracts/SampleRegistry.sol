// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract SampleRegistry {
    enum Stage { Received, Transit, Stored, Research, Result, Disposed, Accepted }

    struct Record {
        Stage stage;
        uint64 timestamp;
        address actor;
        address recipient;
        bytes32 resultHash;
    }

    struct Sample {
        string label;
        address holder;
        address recipient;
        Stage stage;
    }

    uint256 public sampleCount;
    mapping(address => bool) public participants;
    mapping(uint256 => Sample) private samples;
    mapping(uint256 => Record[]) private history;

    event Registered(uint256 indexed id);

    constructor(address[] memory labs) {
        for (uint256 i = 0; i < labs.length; i++) {
            require(labs[i] != address(0), "invalid participant");
            participants[labs[i]] = true;
        }
    }

    function createSample(string calldata label) external returns (uint256 id) {
        require(participants[msg.sender], "unknown participant");
        require(bytes(label).length > 0 && bytes(label).length <= 160, "invalid label");
        id = ++sampleCount;
        samples[id].label = label;
        samples[id].holder = msg.sender;
        record(id, Stage.Received, bytes32(0));
        emit Registered(id);
    }

    modifier heldBySender(uint256 id) {
        Sample storage sample = samples[id];
        require(sample.holder == msg.sender, "not holder");
        require(sample.stage != Stage.Transit, "in transit");
        require(sample.stage != Stage.Disposed, "disposed");
        _;
    }

    function transferSample(uint256 id, address recipient) external heldBySender(id) {
        require(participants[recipient] && recipient != msg.sender, "invalid recipient");
        require(samples[id].stage != Stage.Research, "research in progress");
        // До подтверждения за образец отвечает отправитель.
        samples[id].recipient = recipient;
        record(id, Stage.Transit, bytes32(0));
    }

    function confirmReceipt(uint256 id) external {
        Sample storage sample = samples[id];
        require(sample.stage == Stage.Transit && sample.recipient == msg.sender, "not recipient");
        sample.holder = msg.sender;
        sample.recipient = address(0);
        record(id, Stage.Accepted, bytes32(0));
    }

    function storeSample(uint256 id) external heldBySender(id) {
        Stage stage = samples[id].stage;
        require(stage != Stage.Stored && stage != Stage.Research, "cannot store");
        record(id, Stage.Stored, bytes32(0));
    }

    function startResearch(uint256 id) external heldBySender(id) {
        require(samples[id].stage != Stage.Research, "already started");
        record(id, Stage.Research, bytes32(0));
    }

    function addResearchResult(uint256 id, bytes32 resultHash) external heldBySender(id) {
        require(samples[id].stage == Stage.Research, "research not started");
        require(resultHash != bytes32(0), "empty result");
        record(id, Stage.Result, resultHash);
    }

    function disposeSample(uint256 id) external heldBySender(id) {
        require(samples[id].stage != Stage.Research, "research in progress");
        record(id, Stage.Disposed, bytes32(0));
    }

    function getSample(uint256 id) public view returns (Sample memory) {
        require(samples[id].holder != address(0), "unknown sample");
        return samples[id];
    }

    function getSampleHistory(uint256 id) external view returns (Record[] memory) {
        require(samples[id].holder != address(0), "unknown sample");
        return history[id];
    }

    function record(uint256 id, Stage stage, bytes32 resultHash) private {
        samples[id].stage = stage;
        history[id].push(Record(
            stage, uint64(block.timestamp), msg.sender, samples[id].recipient, resultHash
        ));
    }
}
