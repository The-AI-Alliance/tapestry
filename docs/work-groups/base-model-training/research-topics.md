# Research Topics

| Field       | Value             |
| :---------- | :---------------- |
| Status      | Draft             |
| Confidence  | Medium (3/5)      |
| Created     | December 2, 2026  |
| Last Update | December 2, 2026  |

## Purpose

This document captures some research topics and questions that have been proposed, many of them in [issues](https://github.com/The-AI-Alliance/tapestry/issues/). Capturing them here is a more permanent place than a particular issue, which will eventually need to be closed, etc. The intention is that research members of Tapestry can search this page for problems they might take on. When that happens, we ask that a separate issue be opened for the item, so we can better track what work is being done.

We group the items into categories.

## Consortium Training Research Topics

### Define the inter-node message exchange protocol

See the discussion in issue [#282](https://github.com/The-AI-Alliance/tapestry/issues/282).

### Investigate interoperability between sovereign nodes running the Flower and Slakshna stacks

What would be the minimally-sufficient data to exchange between sovereign nodes running different stacks during consortium learning?

### Investigate training with different accelerator architectures

What is the feasibility of consortium training where different sovereign nodes use different accelerators, e.g., AMD vs. NVIDIA? We can reasonably assume that each node will use the same architecture.

### Dense vs. MoE architectures - which is better for consortium training

MoE has a number of advantages. What are the pros and cons in our context? Is it possible for each sovereign node to train a subset of experts and then it is the experts that are merged, not fine-grained model weights?

### Organize and advance the M0 cultural alignment approaches into a more general purpose, reusable, and robust framework

We should "port" these projects to our standard eval stack that is being developed, as a start.

### Quantify when it is better to do consortium training vs. private training for particular improvement goals

For example, attempting to improve cultural alignment for many cultures simultaneously in the global, public models might break down at some point, when it is now better to post-train separate models for each culture. Can we quantify this inflection point and others like it?

## General Considerations

What research topics would attract the most interest for new participants in Tapestry?
